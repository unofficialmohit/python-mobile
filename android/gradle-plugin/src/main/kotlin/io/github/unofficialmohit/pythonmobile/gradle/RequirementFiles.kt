package io.github.unofficialmohit.pythonmobile.gradle

import java.io.File

private val INCLUDE = Regex("""^\s*(?:-r|-c|--requirement|--constraint)[\s=]*(\S+)""")

/** Returns a requirements file and all files that it includes, so that a change in any of them is noticed. */
internal fun requirementFiles(file: File): Set<File> {
    val found = linkedSetOf<File>()
    fun add(next: File) {
        if (!found.add(next.normalize()) || !next.isFile) return
        for (line in next.readLines()) {
            val name = INCLUDE.find(line)?.groupValues?.get(1) ?: continue
            if ("://" !in name) add(next.resolveSibling(name))
        }
    }
    add(file)
    return found
}
