package io.github.unofficialmohit.pythonmobile.gradle

import java.util.Properties
import org.gradle.api.GradleException
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class UvTest {
    @get:Rule val folder = TemporaryFolder()

    @Test
    fun `there is a uv for every computer that can build Android apps`() {
        val computers =
            listOf("Mac OS X" to "aarch64", "Mac OS X" to "x86_64", "Linux" to "amd64", "Windows 11" to "amd64")
        for ((system, processor) in computers) {
            assertNotNull(Versions.load().uvFile(Uv.computer(system, processor)))
        }
    }

    @Test
    fun `downloads uv once and starts it`() {
        val uv = Uv(folder.root).executable()
        val answer = ProcessBuilder(uv.path, "--version").start().inputStream.reader().readText()
        assertTrue(answer, answer.startsWith("uv ${Versions.load().uv} "))
        val written = uv.lastModified()
        assertEquals(written, Uv(folder.root).executable().lastModified())
        assertEquals(setOf("uv-${Versions.load().uv}", "uv.lock"), folder.root.list().orEmpty().toSet())
    }

    @Test
    fun `refuses a file with another hash`() {
        val values = Properties()
        Versions::class.java.getResourceAsStream("versions.properties").use(values::load)
        values["uv.${Uv.computer()}.sha256"] = "0"
        val error = assertThrows(GradleException::class.java) { Uv(folder.root, Versions(values)).executable() }
        assertTrue(error.message.orEmpty(), "isn't the expected file" in error.message.orEmpty())
        assertEquals(listOf("uv.lock"), folder.root.list().orEmpty().toList())
    }
}
