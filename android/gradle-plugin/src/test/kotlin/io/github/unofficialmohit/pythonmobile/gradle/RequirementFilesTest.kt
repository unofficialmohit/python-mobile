package io.github.unofficialmohit.pythonmobile.gradle

import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class RequirementFilesTest {
    @get:Rule val folder = TemporaryFolder()

    @Test
    fun `follows included files`() {
        fun write(name: String, text: String) = folder.root.resolve(name).apply { parentFile.mkdirs() }.writeText(text)
        write("requirements.txt", "flask # -r not-this.txt\n-r base/all.txt\n--constraint=limits.txt\n")
        write("base/all.txt", "-r more.txt\n-c https://example.com/limits.txt\n")
        write("base/more.txt", "-r ../requirements.txt\n") // a circle must not run forever

        val found = requirementFiles(folder.root.resolve("requirements.txt")).map { it.relativeTo(folder.root).path }
        // a missing file is part of it too: creating it later is a change
        assertEquals(listOf("requirements.txt", "base/all.txt", "base/more.txt", "limits.txt"), found)
    }
}
