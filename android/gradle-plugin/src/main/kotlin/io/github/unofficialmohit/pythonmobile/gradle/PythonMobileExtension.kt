package io.github.unofficialmohit.pythonmobile.gradle

import org.gradle.api.file.ConfigurableFileCollection
import org.gradle.api.file.RegularFileProperty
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
     * Lets an Android library use this plugin, which is otherwise refused.
     *
     * It is for a library that brings Python to apps which don't use this plugin themselves. Only one module of an app
     * can use it, because two with different versions of the same package couldn't work together.
     */
    public val allowLibrary: Property<Boolean>
}
