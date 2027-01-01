package io.github.unofficialmohit.pythonmobile

import io.github.unofficialmohit.pythonmobile.VersionedFolders.Companion.FINISHED
import io.github.unofficialmohit.pythonmobile.VersionedFolders.Companion.SAVED
import io.github.unofficialmohit.pythonmobile.VersionedFolders.Content
import java.io.File
import java.io.IOException
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import kotlin.concurrent.thread
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class VersionedFoldersTest {
    @get:Rule val temporary = TemporaryFolder()

    private val root by lazy { temporary.root.resolve("python-mobile") }
    private var syncs = 0

    /** What a killed app looks like to the code: it never comes back from where it was. */
    private class Killed : Error()

    @Test
    fun fillsEachVersionOnce() {
        assertEquals(FILES, filesIn(install("a")))
        folders().install(listOf(Content("packages", "a") { throw AssertionError("filled again") }))
    }

    @Test
    fun interruptedDeletionLeavesNoHalfFolder() {
        // the app is killed after one file is gone, in every order that a file system can have
        for (first in FILES) {
            install("a")
            install("b")
            val killed =
                folders(delete = { folder ->
                    assertTrue(folder.resolve(first).delete())
                    throw Killed()
                })
            assertThrows(Killed::class.java) { killed.cleanUp(setOf("packages-b")) }
            assertEquals(FILES, filesIn(install("a")))

            folders().cleanUp(setOf("packages-a"))
            assertEquals(setOf("packages-a", "lock"), root.list()?.toSet())
        }
    }

    @Test
    fun replacesHalfFolderOfAnOlderVersion() {
        // what is left after this library's version 0.1 was killed while it deleted the folder
        write(root.resolve("packages-a"), FILES.last())
        assertEquals(FILES, filesIn(install("a")))
    }

    @Test
    fun interruptedFillingStartsAgain() {
        val killed =
            Content("packages", "a") { target ->
                listOf({ write(target, FILES.first()) }, { throw Killed() })
            }
        assertThrows(Killed::class.java) { folders().install(listOf(killed)) }
        assertFalse(root.resolve("packages-a").exists())
        assertEquals(FILES, filesIn(install("a")))
    }

    @Test
    fun failureOfOneJobIsReported() {
        val full = Content("packages", "a") { listOf({}, { throw IOException("No space left on device") }, {}) }
        val error = assertThrows(IOException::class.java) { folders().install(listOf(full)) }
        assertEquals("No space left on device", error.message)
    }

    @Test
    fun jobsRunAtTheSameTime() {
        // each waits for the other, which belongs to another folder
        val both = CountDownLatch(2)
        val meet = {
            both.countDown()
            assertTrue(both.await(10, TimeUnit.SECONDS))
        }
        val contents = listOf("runtime", "packages").map { name -> Content(name, "a") { listOf(meet) } }
        assertEquals(listOf("runtime-a", "packages-a"), folders().install(contents).map { it.name })
    }

    @Test
    fun startWaitsForNoDeletionAndNoStorage() {
        val deleted = mutableListOf<File>()
        val folders = folders(delete = { deleted += it })
        folders.install(listOf(content("a")))
        folders.install(listOf(content("b")))
        assertEquals(0, syncs + deleted.size)
        folders.cleanUp(setOf("packages-b"))
        assertEquals(1, syncs)
        assertEquals(1, deleted.size)
        folders.cleanUp(setOf("packages-b"))
        assertEquals("saved again", 1, syncs)
    }

    @Test
    fun startCanMeetTheCleaningUpOfTheOneBefore() {
        install("a")
        val cleaning = CountDownLatch(1)
        val slow =
            VersionedFolders(root, boot = { "1" }, sync = {
                cleaning.countDown()
                Thread.sleep(200)
            })
        val cleanUp = thread { slow.cleanUp(setOf("packages-a")) }
        assertTrue(cleaning.await(10, TimeUnit.SECONDS))
        assertEquals(FILES, filesIn(install("b")))
        cleanUp.join()
    }

    @Test
    fun unsavedFolderCountsUntilThePhoneRestarts() {
        val folder = install("a", boot = "7")
        folder.resolve(FILES.last()).writeText("") // what a loss of power does to a file that wasn't saved
        assertEquals("unpacked again after the app was killed", "", install("a", boot = "7").resolve(FILES.last()).readText())
        assertEquals(FILES, filesIn(install("a", boot = "8")))
    }

    @Test
    fun savedFolderCountsForever() {
        val folder = install("a", boot = "7")
        folders(boot = "7").cleanUp(setOf("packages-a"))
        folder.resolve("mark").writeText("")
        assertTrue(install("a", boot = "8").resolve("mark").exists())
        assertTrue(install("a", boot = null).resolve("mark").exists())
    }

    @Test
    fun cleaningUpSavesNoIncompleteFolder() {
        install("a", boot = "7").resolve(FILES.last()).writeText("")
        // this start failed before it could fill the folder again
        folders(boot = "8").cleanUp(setOf("packages-a"))
        assertEquals(FILES, filesIn(install("a", boot = "8")))
    }

    @Test
    fun phoneThatDoesNotCountItsStartsSavesAtOnce() {
        val folder = install("a", boot = null)
        assertEquals(1, syncs)
        assertEquals(listOf(SAVED), listOf(SAVED, FINISHED).filter { folder.resolve(it).exists() })
    }

    @Test
    fun nothingToCleanUpBeforeTheFirstStart() {
        folders().cleanUp(emptySet())
        assertFalse(root.exists())
    }

    private fun folders(boot: String? = "1", delete: (File) -> Unit = { it.deleteRecursively() }) =
        VersionedFolders(root, boot = { boot }, sync = { syncs++ }, delete = delete)

    private fun install(version: String, boot: String? = "1"): File =
        folders(boot).install(listOf(content(version))).single()

    private fun content(version: String) =
        Content("packages", version) { target -> FILES.map { name -> ({ write(target, name) }) } }

    private fun write(target: File, name: String) {
        val file = target.resolve(name)
        file.parentFile?.mkdirs()
        file.writeText(name)
    }

    /** The names of all complete files, without the markers. */
    private fun filesIn(folder: File): List<String> =
        folder.walk().filter { it.isFile && it.readText() == it.relativeTo(folder).path }
            .map { it.relativeTo(folder).path }.sorted().toList()

    private companion object {
        val FILES = listOf("package/__init__.py", "package/data.txt", "package/module.py")
    }
}
