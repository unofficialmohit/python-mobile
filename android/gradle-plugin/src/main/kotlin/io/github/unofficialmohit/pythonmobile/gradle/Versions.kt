package io.github.unofficialmohit.pythonmobile.gradle

import java.util.Properties

/** What this version of the plugin works with. One file is generated from versions.toml, the other by the build. */
internal class Versions(private val values: Properties) {
    val library: String = value("library")
    val pythonSeries: String = value("python")
    val uv: String = value("uv")

    /** What the library with Python needs while an app runs. */
    val coroutines: String get() = value("coroutines")

    /** The address and SHA-256 of uv for one kind of computer, or null when there is none. */
    fun uvFile(computer: String): Pair<String, String>? =
        values.getProperty("uv.$computer.url")?.let { it to value("uv.$computer.sha256") }

    private fun value(name: String): String = values.getProperty(name)

    companion object {
        fun load(): Versions {
            val values = Properties()
            for (file in listOf("versions.properties", "dependencies.properties")) {
                Versions::class.java.getResourceAsStream(file).use(values::load)
            }
            return Versions(values)
        }
    }
}
