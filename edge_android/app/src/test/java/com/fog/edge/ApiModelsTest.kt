package com.fog.edge

import org.junit.Assert.assertEquals
import org.junit.Test

class ApiModelsTest {

    @Test
    fun normalizeInferUrl_appendsInferWhenMissing() {
        assertEquals("http://192.168.1.10:8000/infer", AwsApiClient.normalizeInferUrl("http://192.168.1.10:8000"))
        assertEquals("http://192.168.1.10:8000/infer", AwsApiClient.normalizeInferUrl("http://192.168.1.10:8000/"))
        assertEquals("http://192.168.1.10:8000/infer", AwsApiClient.normalizeInferUrl("http://192.168.1.10:8000/infer"))
    }
}
