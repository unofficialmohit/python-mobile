package io.github.unofficialmohit.pythonmobile.gradle

import javax.inject.Inject
import org.gradle.api.DefaultTask
import org.gradle.api.GradleException
import org.gradle.api.file.ConfigurableFileCollection
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.file.FileCollection
import org.gradle.api.file.FileSystemOperations
import org.gradle.api.file.FileTree
import org.gradle.api.tasks.InputFiles
import org.gradle.api.tasks.OutputDirectory
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction
import org.gradle.work.DisableCachingByDefault

/** Copies the app's own Python modules to the folder of the assets where the library looks for them. */
@DisableCachingByDefault(because = "copying a few files again is faster")
public abstract class CopyPythonModules : DefaultTask() {
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    public abstract val modules: ConfigurableFileCollection

    @get:OutputDirectory
    public abstract val assets: DirectoryProperty

    @get:Inject
    protected abstract val files: FileSystemOperations

    @TaskAction
    internal fun copy() {
        modules.asFileTree.visit {
            if (isDirectory && name.startsWith("_")) {
                throw GradleException(
                    "Android leaves out folders whose name starts with _, so rename this one of your Python modules: $path"
                )
            }
        }
        files.sync {
            from(modules)
            into(assets.dir("python"))
        }
    }
}

/** Leaves out what an app doesn't need from folders with Python modules. */
internal fun withoutExtras(modules: FileCollection): FileTree =
    modules.asFileTree.matching {
        exclude("**/.*", "**/.*/**", "**/__pycache__/**", "**/*.pyc", "requirements*.txt", "pylock*.toml")
    }
