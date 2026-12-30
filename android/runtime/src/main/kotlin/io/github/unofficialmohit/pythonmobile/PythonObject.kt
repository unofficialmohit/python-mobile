package io.github.unofficialmohit.pythonmobile

/**
 * Owns one reference to a Python object. Create, use and close it only while holding Python's lock.
 *
 * @param handle a new reference; 0 means that Python raised an exception, which this throws
 */
internal class PythonObject(val handle: Long) : AutoCloseable {
    init {
        if (handle == 0L) throw Interpreter.pendingError()
    }

    override fun close() = NativeRuntime.releaseObject(handle)

    fun value(): PythonValue = read(handle, depth = 0)

    companion object {
        /** Deeper nesting is taken for a structure that contains itself. */
        private const val MAXIMUM_DEPTH = 200

        fun of(value: PythonValue): PythonObject =
            when (val content = value.content) {
                null -> PythonObject(NativeRuntime.none())
                is Boolean -> PythonObject(NativeRuntime.fromBoolean(content))
                is Long -> PythonObject(NativeRuntime.fromLong(content))
                is Double -> PythonObject(NativeRuntime.fromDouble(content))
                is String -> PythonObject(NativeRuntime.fromText(content.encodeToByteArray()))
                is ByteArray -> PythonObject(NativeRuntime.fromBytes(content))
                is List<*> -> list(value.arrayValue.orEmpty())
                else -> dict(value.dictionaryValue.orEmpty())
            }

        private fun list(items: List<PythonValue>): PythonObject =
            PythonObject(NativeRuntime.newList()).filledBy { list ->
                for (item in items) of(item).use { check(NativeRuntime.append(list, it.handle)) }
            }

        private fun dict(entries: Map<String, PythonValue>): PythonObject =
            PythonObject(NativeRuntime.newDict()).filledBy { dict ->
                for ((name, item) in entries) {
                    of(PythonValue(name)).use { key ->
                        of(item).use { check(NativeRuntime.set(dict, key.handle, it.handle)) }
                    }
                }
            }

        /** Returns this object, or closes it when [fill] fails. */
        private inline fun PythonObject.filledBy(fill: (Long) -> Unit): PythonObject {
            try {
                fill(handle)
            } catch (error: Throwable) {
                close()
                throw error
            }
            return this
        }

        private fun check(succeeded: Boolean) {
            if (!succeeded) throw Interpreter.pendingError()
        }

        private fun read(handle: Long, depth: Int): PythonValue {
            if (depth >= MAXIMUM_DEPTH) {
                throw PythonException.UnsupportedResult("it is nested more than $MAXIMUM_DEPTH levels deep")
            }
            val content: Any? = when (Kind.entries[NativeRuntime.kindOf(handle)]) {
                Kind.NONE -> null
                Kind.BOOL -> NativeRuntime.toBoolean(handle)
                Kind.INT -> LongArray(1).also { check(NativeRuntime.toLong(handle, it)) }[0]
                Kind.DOUBLE -> NativeRuntime.toDouble(handle)
                Kind.STRING -> text(handle)
                Kind.BYTES -> NativeRuntime.toBytes(handle)
                Kind.SEQUENCE -> readList(handle, depth + 1)
                Kind.DICT -> readDict(handle, depth + 1)
                Kind.OTHER -> throw PythonException.UnsupportedResult("${typeName(handle)} has no Kotlin type")
            }
            return PythonValue(content)
        }

        private fun readList(handle: Long, depth: Int): List<PythonValue> =
            PythonObject(NativeRuntime.toList(handle)).use { list ->
                List(NativeRuntime.count(list.handle)) { index ->
                    read(NativeRuntime.get(list.handle, index), depth)
                }
            }

        private fun readDict(handle: Long, depth: Int): Map<String, PythonValue> =
            buildMap {
                val cursor = LongArray(3)
                while (NativeRuntime.next(handle, cursor)) {
                    val (_, key, item) = cursor
                    if (Kind.entries[NativeRuntime.kindOf(key)] != Kind.STRING) {
                        throw PythonException.UnsupportedResult("a dictionary key is ${typeName(key)}, not str")
                    }
                    put(text(key), read(item, depth))
                }
            }

        private fun text(handle: Long): String =
            NativeRuntime.toText(handle)?.decodeToString() ?: throw Interpreter.pendingError()

        private fun typeName(handle: Long): String = NativeRuntime.typeName(handle).decodeToString()
    }
}
