package com.example;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

public class AuthServiceTest {

    @Test
    public void testVerifyCode() {
        AuthService service = new AuthService();
        assertTrue(service.verifyCode("13800138000", "123456"));
        assertFalse(service.verifyCode("13800138000", "000000"));
        assertFalse(service.verifyCode(null, "123456"));
    }
}
