package io.github.unofficialmohit.pythonmobile

import java.io.File
import java.io.RandomAccessFile
import java.util.UUID
import java.util.concurrent.ExecutionException
import java.util.concurrent.Executors

/**
 * Folders in [root] that are filled once per version, such as `packages-<version>`.
 *
 * Android can end the app at any moment, also while a folder is being filled or deleted. So a folder counts only when
 * a marker in it says that it is complete, and it gets another name before anything in it is deleted.
 *
 * What was written reaches the storage only later, and a phone that loses its power before that has empty files. Only
 * [SAVED] excludes that. Until then [FINISHED] holds the number of the phone's [boot], and counts until the next one.
 */
internal class VersionedFolders(
    private val root: File,
    private val boot: () -> String?,
    private val sync: () -> Unit,
    private val delete: (File) -> Unit = { it.deleteRecursively() },
) {
    /** What belongs into a folder. [jobs] returns the work that fills it, which several threads share. */
    class Content(val name: String, val version: String, val jobs: (File) -> List<() -> Unit>) {
        val folderName: String get() = "$name-$version"
    }

    /** Returns the folder of each content. The ones that don't exist yet are all filled at the same time. */
    fun install(contents: List<Content>): List<File> {
        val targets = contents.map { root.resolve(it.folderName) }
        if (targets.all(::isComplete)) return targets
        root.mkdirs()
        locked {
            val missing = contents.zip(targets).filterNot { (_, target) -> isComplete(target) }
            val partials = missing.map { (content, _) -> root.resolve("${content.name}.partial") }
            // versions of this library before 0.2.0 deleted folders in place, which can have left half of a target
            (missing.map { (_, target) -> target } + partials).forEach(::discard)
            partials.forEach { it.mkdirs() }
            runAll(missing.zip(partials).flatMap { (item, partial) -> item.first.jobs(partial) })

            val number = boot()
            if (number == null) save(partials) else partials.forEach { it.resolve(FINISHED).writeText(number) }
            for ((item, partial) in missing.zip(partials)) {
                val target = item.second
                if (!partial.renameTo(target)) throw PythonException.StartFailed("can't create $target")
            }
        }
        return targets
    }

    /**
     * Makes sure that the folders named in [current] survive a loss of power, and deletes all others.
     *
     * That can take a while, so nothing should wait for it. If the app ends before, the next start does the rest.
     */
    fun cleanUp(current: Set<String>) {
        if (!root.isDirectory) return
        locked { // so that no other process is filling a folder now
            val (used, old) = folders().filterNot(::isDiscarded).partition { it.name in current }
            save(used.filter { isComplete(it) && !it.resolve(SAVED).isFile })
            old.forEach(::discard)
        }
        folders().filter(::isDiscarded).forEach(delete)
    }

    private fun save(folders: List<File>) {
        if (folders.isEmpty()) return
        sync()
        folders.forEach { it.resolve(SAVED).createNewFile() }
    }

    private fun isComplete(folder: File): Boolean {
        if (folder.resolve(SAVED).isFile) return true
        val finished = folder.resolve(FINISHED)
        return finished.isFile && finished.readText() == boot()
    }

    /** Takes its name from a folder, so that nothing uses it anymore, even if the app ends before it is deleted. */
    private fun discard(folder: File) {
        if (!folder.exists()) return
        val discarded = root.resolve("${UUID.randomUUID()}$DISCARDED")
        if (!folder.renameTo(discarded)) throw PythonException.StartFailed("can't replace $folder")
    }

    private fun isDiscarded(folder: File) = folder.name.endsWith(DISCARDED)

    private fun folders(): List<File> = root.listFiles().orEmpty().filter { it.isDirectory }

    /**
     * An app can have several processes, and each can start its own Python. The lock of a file is only for them: a
     * second thread would get an exception. That can be a new start, while the one before failed and still cleans up.
     */
    private fun locked(body: () -> Unit) {
        synchronized(THREADS) {
            RandomAccessFile(root.resolve("lock"), "rw").use { file -> file.channel.lock().use { body() } }
        }
    }

    private fun runAll(jobs: List<() -> Unit>) {
        val threads = Executors.newFixedThreadPool(jobs.size.coerceIn(1, Runtime.getRuntime().availableProcessors()))
        try {
            // waits for all of them, also after a failure
            threads.invokeAll(jobs.map { job -> Executors.callable { job() } }).forEach { it.get() }
        } catch (error: ExecutionException) {
            throw error.cause ?: error
        } finally {
            threads.shutdown()
        }
    }

    companion object {
        const val FINISHED = ".python-mobile-finished"
        const val SAVED = ".python-mobile-saved"
        private const val DISCARDED = ".discarded"
        private val THREADS = Any()
    }
}
