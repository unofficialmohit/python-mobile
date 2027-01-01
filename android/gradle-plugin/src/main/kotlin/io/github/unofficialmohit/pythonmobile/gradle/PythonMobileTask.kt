package io.github.unofficialmohit.pythonmobile.gradle

import java.io.ByteArrayOutputStream
import javax.inject.Inject
import org.gradle.api.DefaultTask
import org.gradle.api.GradleException
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputDirectory
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.Internal
import org.gradle.api.tasks.Optional
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.process.ExecOperations
import org.gradle.work.DisableCachingByDefault

/** A task that starts `python-mobile`, the command that also adds packages to iOS apps. */
@DisableCachingByDefault(because = "each kind of task decides for itself")
public abstract class PythonMobileTask : DefaultTask() {
    /** The version of `python-mobile-tools` on PyPI. */
    @get:Input
    public abstract val toolsVersion: Property<String>

    @get:Input
    public abstract val pythonSeries: Property<String>

    @get:Internal
    public abstract val uvFolder: DirectoryProperty

    /** A wheel of `python-mobile-tools` to use instead of the one on PyPI. */
    @get:InputFile
    @get:Optional
    @get:PathSensitive(PathSensitivity.NONE)
    public abstract val localTools: RegularFileProperty

    /** A folder to use instead of the compiled packages of the release. */
    @get:InputDirectory
    @get:Optional
    @get:PathSensitive(PathSensitivity.RELATIVE)
    public abstract val localPackages: DirectoryProperty

    @get:Inject
    protected abstract val processes: ExecOperations

    protected fun pythonMobile(vararg arguments: String) {
        val uv = Uv(uvFolder.get().asFile).executable()
        val tools = localTools.orNull?.asFile?.path ?: "python-mobile-tools==${toolsVersion.get()}"
        val packages = localPackages.orNull?.let { listOf("--wheels", it.asFile.path) }.orEmpty()
        val errors = ByteArrayOutputStream()
        val result =
            processes.exec {
                // uv downloads Python itself when this computer has no matching one
                commandLine(uv, "tool", "run", "--quiet", "--python", pythonSeries.get(), "--from", tools)
                args("python-mobile", *arguments)
                args(packages)
                errorOutput = errors
                isIgnoreExitValue = true
            }
        if (result.exitValue != 0) throw GradleException(errors.toString(Charsets.UTF_8).trim())
    }

    protected fun noSources(sources: Boolean): Array<String> = if (sources) emptyArray() else arrayOf("--no-sources")
}
