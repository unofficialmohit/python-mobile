package io.github.unofficialmohit.pythonmobile.gradle

import java.io.File
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.provider.Provider
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputFiles
import org.gradle.api.tasks.Internal
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction
import org.gradle.api.tasks.options.Option
import org.gradle.work.DisableCachingByDefault

/**
 * Chooses the exact versions of the packages in `requirements.txt` and everything they need.
 *
 * Versions that are already in the lock file stay as long as they fit. The file belongs into the app's repository.
 */
@DisableCachingByDefault(because = "the result also depends on what PyPI has")
public abstract class LockPythonPackages : PythonMobileTask() {
    @get:Internal
    public abstract val requirements: RegularFileProperty

    /** The requirements and every file that they include. */
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.NONE)
    public val requirementFiles: Provider<Set<File>> = requirements.map { requirementFiles(it.asFile) }

    @get:OutputFile
    public abstract val lockFile: RegularFileProperty

    @get:Input
    @get:Option(option = "upgrade", description = "Choose the newest versions again.")
    public abstract val upgrade: Property<Boolean>

    init {
        outputs.upToDateWhen { !upgrade.get() }
    }

    @TaskAction
    internal fun lock() {
        val files = arrayOf(requirements.get().asFile.path, lockFile.get().asFile.path)
        val options = if (upgrade.get()) arrayOf("--upgrade") else emptyArray()
        pythonMobile("android-lock", *files, *options)
    }
}
