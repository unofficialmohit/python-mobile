package io.github.unofficialmohit.pythonmobile.gradle

import com.android.build.api.dsl.CommonExtension
import com.android.build.api.variant.AndroidComponentsExtension
import com.android.build.api.variant.LibraryAndroidComponentsExtension
import org.gradle.api.GradleException
import org.gradle.api.Plugin
import org.gradle.api.Project
import org.gradle.kotlin.dsl.assign
import org.gradle.kotlin.dsl.create
import org.gradle.kotlin.dsl.getByType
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
        project.dependencies.add("implementation", "io.github.unofficialmohit:python-mobile:${versions.library}")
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
