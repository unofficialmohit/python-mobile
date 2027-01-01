package io.github.unofficialmohit.pythonmobile.gradle

import org.gradle.api.file.ConfigurableFileCollection
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.ListProperty
import org.gradle.api.provider.Property
import org.gradle.api.provider.SetProperty

/** The settings in an app's `pythonMobile { }`. */
public interface PythonMobileExtension {
    /** The list of Python packages. By default `requirements.txt` next to the app's build file, if there is one. */
    public val requirements: RegularFileProperty

    /** Where the exact versions of the packages are kept. By default `pylock.toml` next to [requirements]. */
    public val lockFile: RegularFileProperty

    /**
     * The processor types to add packages for: `arm64-v8a`, `x86_64` or both. With an empty set, the app gets none.
     *
     * By default the ones that the app is limited to, otherwise both.
     */
    public val abis: SetProperty<String>

    /**
     * The app's own Python modules, if they aren't in `src/main/assets/python`: folders, whose contents are copied into
     * the app, and single files.
     */
    public val modules: ConfigurableFileCollection

    /**
     * Files and folders of the packages to leave out, such as `**\/tests`, `twisted/conch/ssh` or `lxml/html/diff*.so`.
     *
     * They are seen from the folder with all packages. `*` stands for any part of a name, and `**` for any folders.
     */
    public val exclude: ListProperty<String>

    /**
     * Whether the app contains the source code of Python's library and of the packages, next to the compiled files that
     * Python runs. By default it does, because some packages read their own source.
     */
    public val sources: Property<Boolean>

    /**
     * Whether the app contains the parts of Python's library that are for developers: `_pyrepl`, `pdb`, `profiling`,
     * `pydoc_data`, `unittest` and `_remote_debugging`. By default it does. `doctest` and `cProfile` need them.
     */
    public val developerTools: Property<Boolean>

    /**
     * Lets an Android library use this plugin, which is otherwise refused.
     *
     * It is for a library that brings Python to apps which don't use this plugin themselves. Only one module of an app
     * can use it, because two with different versions of the same package couldn't work together.
     */
    public val allowLibrary: Property<Boolean>
}
