package io.github.unofficialmohit.pythonmobile

import java.io.File
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class PythonValueTest {
    @Test
    fun convertsKotlinTypes() {
        assertTrue(PythonValue.of(null).isNone)
        assertEquals(true, PythonValue.of(true).boolValue)
        assertEquals(7L, PythonValue.of(7).intValue)
        assertEquals(7L, PythonValue.of(7.toByte()).intValue)
        assertEquals(0.5, PythonValue.of(0.5f).doubleValue)
        assertEquals("text", PythonValue.of(StringBuilder("text")).stringValue)
        assertEquals("/a/b", PythonValue.of(File("/a/b")).stringValue)
        assertEquals(PythonValue.of(listOf(1, null)), PythonValue.of(arrayOf(1, null)))
        assertEquals(3L, PythonValue.of(mapOf("a" to listOf(1, 2, 3)))["a"]?.get(2)?.intValue)
    }

    @Test
    fun rejectsOtherTypes() {
        assertThrows(IllegalArgumentException::class.java) { PythonValue.of(Any()) }
        assertThrows(IllegalArgumentException::class.java) { PythonValue.of(mapOf(1 to "a")) }
    }

    @Test
    fun accessorsReturnNullForAnotherType() {
        val text = PythonValue.of("1")
        assertNull(text.intValue)
        assertNull(text.doubleValue)
        assertNull(text["key"])
        assertNull(text[0])
        assertNull(PythonValue.of(listOf(1))[1])
        assertNull(PythonValue.of(1).boolValue)
        assertEquals(1.0, PythonValue.of(1).doubleValue)
    }

    @Test
    fun comparesBytesByContent() {
        val bytes = byteArrayOf(1, 2)
        val value = PythonValue.of(bytes)
        assertEquals(PythonValue.of(byteArrayOf(1, 2)), value)
        assertEquals(PythonValue.of(byteArrayOf(1, 2)).hashCode(), value.hashCode())
        assertNotEquals(PythonValue.of(listOf(1, 2)), value)
        bytes[0] = 9 // the value holds a copy
        assertArrayEquals(byteArrayOf(1, 2), value.bytesValue)
    }
}
