package io.github.unofficialmohit.pythonmobile.gradle

import org.gradle.api.file.DirectoryProperty
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.ListProperty
import org.gradle.api.provider.Property
import org.gradle.api.provider.SetProperty
import org.gradle.api.tasks.CacheableTask
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.OutputDirectory
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction

/** Downloads the packages of a lock file and sorts their files into native libraries and assets. */
@CacheableTask
public abstract class PreparePythonPackages : PythonMobileTask() {
    @get:InputFile
    @get:PathSensitive(PathSensitivity.NONE)
    public abstract val lockFile: RegularFileProperty

    /** The `minSdk` of every variant. The packages are the same for all, so they have to fit the lowest. */
    @get:Input
    public abstract val minimumApis: SetProperty<Int>

    @get:Input
    public abstract val abis: SetProperty<String>

    @get:Input
    public abstract val exclude: ListProperty<String>

    @get:Input
    public abstract val sources: Property<Boolean>

    @get:OutputDirectory
    public abstract val libraries: DirectoryProperty

    @get:OutputDirectory
    public abstract val assets: DirectoryProperty

    @TaskAction
    internal fun prepare() {
        val folders = listOf(libraries, assets).map { it.get().asFile }
        folders.forEach { it.deleteRecursively() }
        pythonMobile(
            "android-package",
            lockFile.get().asFile.path,
            *arrayOf("--libraries", folders[0].path, "--assets", folders[1].path),
            *arrayOf("--min-sdk", minimumApis.get().min().toString()),
            *abis.get().sorted().flatMap { listOf("--abi", it) }.toTypedArray(),
            // in one word, because a pattern can start with a hyphen
            *exclude.get().map { "--exclude=$it" }.toTypedArray(),
            *noSources(sources.get()),
        )
    }
}
