package io.github.unofficialmohit.pythonmobile.gradle

import com.android.build.api.dsl.CommonExtension
import com.android.build.api.variant.AndroidComponentsExtension
import com.android.build.api.variant.LibraryAndroidComponentsExtension
import org.gradle.api.GradleException
import org.gradle.api.Plugin
import org.gradle.api.Project
import org.gradle.api.artifacts.Dependency
import org.gradle.api.artifacts.ProjectDependency
import org.gradle.api.attributes.Usage
import org.gradle.api.tasks.TaskProvider
import org.gradle.kotlin.dsl.assign
import org.gradle.kotlin.dsl.create
import org.gradle.kotlin.dsl.getByType
import org.gradle.kotlin.dsl.named
import org.gradle.kotlin.dsl.register
import org.gradle.kotlin.dsl.withType

/** Adds Python to an Android app, together with the packages in its `requirements.txt`. */
public class PythonMobilePlugin : Plugin<Project> {
    override fun apply(project: Project) {
        val extension = project.extensions.create<PythonMobileExtension>("pythonMobile")
        val default = project.layout.projectDirectory.file("requirements.txt")
        extension.requirements.convention(project.provider { default.takeIf { it.asFile.isFile } })
        extension.lockFile.convention(
            project.layout.file(extension.requirements.map { it.asFile.resolveSibling("pylock.toml") })
        )
        extension.sources.convention(true)
        extension.developerTools.convention(true)
        extension.allowLibrary.convention(false)

        project.pluginManager.withPlugin("com.android.application") { addPython(project, extension) }
        project.pluginManager.withPlugin("com.android.library") {
            // the build file's settings are known only now
            project.extensions.getByType<LibraryAndroidComponentsExtension>().finalizeDsl {
                if (!extension.allowLibrary.get()) {
                    throw GradleException("Apply python-mobile's plugin to the app, not to a library: ${project.path}")
                }
            }
            addPython(project, extension)
        }
    }

    private fun addPython(project: Project, extension: PythonMobileExtension) {
        val versions = Versions.load()
        addLibrary(project, extension, versions)
        configureTools(project, versions)

        val lock =
            project.tasks.register<LockPythonPackages>("lockPythonPackages") {
                description = "Chooses the exact versions of the Python packages and writes them to pylock.toml."
                requirements = extension.requirements
                lockFile = extension.lockFile
                upgrade.convention(false)
            }
        val prepare =
            project.tasks.register<PreparePythonPackages>("preparePythonPackages") {
                description = "Downloads the Python packages and arranges them for the APK."
                lockFile = lock.flatMap { it.lockFile }
                abis = extension.abis
                exclude = extension.exclude
                sources = extension.sources
            }
        val copy =
            project.tasks.register<CopyPythonModules>("copyPythonModules") {
                description = "Copies the app's own Python modules into its assets."
                group = "python-mobile"
                modules.from(withoutExtras(extension.modules))
            }

        val android = project.extensions.getByType(AndroidComponentsExtension::class.java)
        android.finalizeDsl { app -> extension.abis.convention(processors(app as CommonExtension)) }
        android.onVariants { variant ->
            if (extension.modules.from.isNotEmpty()) {
                variant.sources.assets?.addGeneratedSourceDirectory(copy, CopyPythonModules::assets)
            }
            if (extension.requirements.isPresent && extension.abis.get().isNotEmpty()) {
                prepare.configure { minimumApis.add(variant.minSdk.apiLevel) }
                variant.sources.jniLibs?.addGeneratedSourceDirectory(prepare, PreparePythonPackages::libraries)
                variant.sources.assets?.addGeneratedSourceDirectory(prepare, PreparePythonPackages::assets)
            }
        }
    }

    /**
     * Adds the library with Python, or a smaller copy of it.
     *
     * The code of the app is compiled with the published library in both cases, because an editor can't see a copy that
     * isn't built yet.
     */
    private fun addLibrary(project: Project, extension: PythonMobileExtension, versions: Versions) {
        val published = project.dependencies.create("io.github.unofficialmohit:python-mobile:${versions.library}")
        val publishedFile =
            project.dependencies.create("io.github.unofficialmohit:python-mobile:${versions.library}@aar")
        val slim =
            project.tasks.register<SlimPythonLibrary>("slimPythonLibrary") {
                description = "Leaves the parts out of Python that the app doesn't want."
                library.from(project.configurations.detachedConfiguration(publishedFile))
                sources = extension.sources
                developerTools = extension.developerTools
                output = project.layout.buildDirectory.file("python-mobile/python-mobile.aar")
            }
        val isLibrary = project.pluginManager.hasPlugin("com.android.library")
        val smaller =
            if (isLibrary) offerCopy(project, slim, versions) else project.dependencies.create(project.files(slim))
        // the copy can't say what it needs itself
        val copy = listOf(smaller, project.dependencies.create(versions.coroutines))
        val isWhole = extension.sources.zip(extension.developerTools) { sources, tools -> sources && tools }

        fun add(configuration: String, choose: (Boolean) -> List<Dependency>) {
            project.configurations.named(configuration) { dependencies.addAllLater(isWhole.map(choose)) }
        }
        add("implementation") { whole -> if (whole) listOf(published) else emptyList() }
        add("compileOnly") { whole -> if (whole) emptyList() else listOf(published) }
        add("runtimeOnly") { whole -> if (whole) emptyList() else copy }
    }

    /**
     * Makes the smaller copy a second result of this module, besides its AAR, and returns the dependency on it.
     *
     * Android's plugin builds no AAR of a library that depends on the file itself, because the AAR would lack what is
     * in the file. This way the app gets both from the module. The capability tells Gradle which one is meant.
     */
    private fun offerCopy(project: Project, slim: TaskProvider<SlimPythonLibrary>, versions: Versions): Dependency {
        val capability = "io.github.unofficialmohit:python-mobile-slim:${versions.library}"
        project.configurations.consumable("slimPythonElements") {
            attributes { attribute(Usage.USAGE_ATTRIBUTE, project.objects.named(Usage.JAVA_RUNTIME)) }
            outgoing.capability(capability)
            outgoing.artifact(slim.flatMap { it.output }) { type = "aar" }
        }
        // the newer functions for this aren't in every Gradle that the plugin works with
        val module = project.dependencies.project(mapOf("path" to project.path)) as ProjectDependency
        return module.apply { capabilities { requireCapability(capability) } }
    }

    /**
     * The processor types that the app is limited to, otherwise all that Python runs on.
     *
     * The parameter isn't an `ApplicationExtension`, because that differs between versions 8 and 9 of Android's plugin.
     */
    private fun processors(app: CommonExtension): Set<String> {
        val chosen = app.defaultConfig.ndk.abiFilters
        // without a limit for the whole app, some variant contains every processor type
        if (chosen.isEmpty()) return PYTHON_ABIS
        return chosen + (app.buildTypes + app.productFlavors).flatMap { it.ndk.abiFilters }
    }

    private fun configureTools(project: Project, versions: Versions) {
        val build = project.isolated.rootProject.projectDirectory
        project.tasks.withType<PythonMobileTask>().configureEach {
            group = "python-mobile"
            toolsVersion = versions.library
            pythonSeries = versions.pythonSeries
            uvFolder = project.gradle.gradleUserHomeDir.resolve("caches/python-mobile")
            // for the examples in python-mobile's own repository
            localTools = project.providers.gradleProperty("python-mobile.tools").map(build::file)
            localPackages = project.providers.gradleProperty("python-mobile.packages").map(build::dir)
        }
    }

    private companion object {
        val PYTHON_ABIS = setOf("arm64-v8a", "x86_64")
    }
}
