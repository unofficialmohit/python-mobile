package io.github.unofficialmohit.pythonmobile.gradle

import org.gradle.api.file.ConfigurableFileCollection
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.CacheableTask
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputFiles
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction

/** Leaves parts out of the library with Python, which a release has only as a whole. */
@CacheableTask
public abstract class SlimPythonLibrary : PythonMobileTask() {
    /** The published library, one file. */
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.NONE)
    public abstract val library: ConfigurableFileCollection

    @get:Input
    public abstract val sources: Property<Boolean>

    @get:Input
    public abstract val developerTools: Property<Boolean>

    @get:OutputFile
    public abstract val output: RegularFileProperty

    @TaskAction
    internal fun slim() {
        pythonMobile(
            "slim-python",
            library.singleFile.path,
            *arrayOf("--output", output.get().asFile.path),
            *noSources(sources.get()),
            *if (developerTools.get()) emptyArray() else arrayOf("--no-developer-tools"),
        )
    }
}
