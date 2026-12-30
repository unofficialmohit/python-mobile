package io.github.unofficialmohit.pythonmobile

import java.io.File

/** A value that crossed the border between Kotlin and Python. */
public class PythonValue internal constructor(
    /** null, Boolean, Long, Double, String, ByteArray, List<PythonValue> or Map<String, PythonValue>, nothing else */
    internal val content: Any?,
) {
    public val isNone: Boolean get() = content == null

    public val boolValue: Boolean? get() = content as? Boolean

    public val intValue: Long? get() = content as? Long

    /** The number, also when Python returned an `int`. */
    public val doubleValue: Double? get() = (content as? Number)?.toDouble()

    public val stringValue: String? get() = content as? String

    public val bytesValue: ByteArray? get() = content as? ByteArray

    @Suppress("UNCHECKED_CAST") // the constructor's callers put nothing else into a list
    public val arrayValue: List<PythonValue>? get() = content as? List<PythonValue>

    @Suppress("UNCHECKED_CAST") // nor into a map
    public val dictionaryValue: Map<String, PythonValue>? get() = content as? Map<String, PythonValue>

    /** The value for [key], or null when this is no dictionary or has no such key. */
    public operator fun get(key: String): PythonValue? = dictionaryValue?.get(key)

    /** The item at [index], or null when this is no array or is shorter. */
    public operator fun get(index: Int): PythonValue? = arrayValue?.getOrNull(index)

    override fun equals(other: Any?): Boolean =
        when {
            other !is PythonValue -> false
            content is ByteArray -> other.content is ByteArray && content.contentEquals(other.content)
            else -> content == other.content
        }

    override fun hashCode(): Int = if (content is ByteArray) content.contentHashCode() else content.hashCode()

    override fun toString(): String =
        when (content) {
            null -> "None"
            is ByteArray -> "${content.size} bytes"
            else -> content.toString()
        }

    public companion object {
        /** Python's `None`. */
        public val NONE: PythonValue = PythonValue(null)

        /**
         * Converts a Kotlin value: null, booleans, numbers, text, byte arrays, files (as their path), and lists, arrays
         * and maps of those.
         *
         * @throws IllegalArgumentException for anything else
         */
        public fun of(value: Any?): PythonValue =
            when (value) {
                null -> NONE
                is PythonValue -> value
                is Boolean, is Long, is Double, is String -> PythonValue(value)
                is Byte, is Short, is Int -> PythonValue((value as Number).toLong())
                is Float -> PythonValue(value.toDouble())
                is CharSequence, is Char -> PythonValue(value.toString())
                is ByteArray -> PythonValue(value.copyOf())
                is File -> PythonValue(value.path)
                is Iterable<*> -> PythonValue(value.map(::of))
                is Array<*> -> PythonValue(value.map(::of))
                is Map<*, *> -> PythonValue(value.entries.associate { (key, item) -> name(key) to of(item) })
                else -> throw IllegalArgumentException("${value.javaClass.name} can't be passed to Python.")
            }

        private fun name(key: Any?): String =
            key as? String ?: throw IllegalArgumentException("A key of a map for Python must be a String, not $key.")
    }
}
