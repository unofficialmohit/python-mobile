package io.github.unofficialmohit.pythonmobile

/**
 * The functions of `CPythonRuntime.h`, whose comments describe them. `jni.c` connects the two.
 *
 * Objects are handles, and 0 stands for a pending Python exception. Text is UTF-8.
 */
internal object NativeRuntime {
    external fun libraryPath(): ByteArray?

    /** Waits until everything written so far is on the phone's storage. */
    external fun syncFiles()

    /** [connectivityManager] is for compiled packages that ask Android for the DNS servers. */
    external fun start(home: ByteArray, connectivityManager: Any?): ByteArray?

    external fun acquire(): Int

    external fun release(state: Int)

    external fun run(source: ByteArray): Boolean

    external fun call(module: ByteArray, function: ByteArray, arguments: Long, keywords: Long): Long

    /** The type, message and traceback of the pending exception, which is cleared. */
    external fun takeError(): Array<ByteArray>?

    external fun none(): Long

    external fun fromBoolean(value: Boolean): Long

    external fun fromLong(value: Long): Long

    external fun fromDouble(value: Double): Long

    external fun fromText(value: ByteArray): Long

    external fun fromBytes(value: ByteArray): Long

    external fun newList(): Long

    external fun append(list: Long, item: Long): Boolean

    external fun newDict(): Long

    external fun set(dict: Long, key: Long, value: Long): Boolean

    external fun releaseObject(value: Long)

    /** An index into [Kind]. */
    external fun kindOf(value: Long): Int

    external fun typeName(value: Long): ByteArray

    external fun toBoolean(value: Long): Boolean

    /** Writes the number to `result[0]`. */
    external fun toLong(value: Long, result: LongArray): Boolean

    external fun toDouble(value: Long): Double

    external fun toText(value: Long): ByteArray?

    external fun toBytes(value: Long): ByteArray

    external fun toList(value: Long): Long

    external fun count(list: Long): Int

    external fun get(list: Long, index: Int): Long

    /** Steps through a dict. `cursor` starts as three zeros and receives the key and value in its last two places. */
    external fun next(dict: Long, cursor: LongArray): Boolean
}

/** What a Python object is, in the order of `pm_kind`. */
internal enum class Kind { NONE, BOOL, INT, DOUBLE, STRING, BYTES, SEQUENCE, DICT, OTHER }
