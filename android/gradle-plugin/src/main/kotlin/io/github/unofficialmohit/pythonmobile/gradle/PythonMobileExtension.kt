package io.github.unofficialmohit.pythonmobile.gradle

import org.gradle.api.file.RegularFileProperty

/** The settings in an app's `pythonMobile { }`. */
public interface PythonMobileExtension {
    /** The list of Python packages. By default `requirements.txt` next to the app's build file, if there is one. */
    public val requirements: RegularFileProperty
}
