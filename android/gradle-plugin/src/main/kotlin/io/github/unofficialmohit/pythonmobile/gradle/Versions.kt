package io.github.unofficialmohit.pythonmobile.gradle

import java.util.Properties

/** What this version of the plugin works with. The file is generated from versions.toml. */
internal class Versions(private val values: Properties) {
    val library: String = value("library")
    val pythonSeries: String = value("python")
    val uv: String = value("uv")

    /** The address and SHA-256 of uv for one kind of computer, or null when there is none. */
    fun uvFile(computer: String): Pair<String, String>? =
        values.getProperty("uv.$computer.url")?.let { it to value("uv.$computer.sha256") }

    private fun value(name: String): String = values.getProperty(name)

    companion object {
        fun load(): Versions =
            Versions(Properties().apply { Versions::class.java.getResourceAsStream("versions.properties").use(::load) })
    }
}
