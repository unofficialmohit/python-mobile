package io.github.unofficialmohit.pythonmobile

import java.io.File

/** How [Python.start] sets up the interpreter. */
public class PythonConfiguration(
    /**
     * Folders with the app's own Python modules, searched before everything else. By default the folder `python` in
     * the app's assets, if there is one.
     */
    public val modulePaths: List<File>? = null,
    /** Values for Python's `os.environ`. */
    public val environment: Map<String, String> = emptyMap(),
)
