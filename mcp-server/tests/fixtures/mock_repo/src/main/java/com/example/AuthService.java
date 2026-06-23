package com.example;

public class AuthService {

    public boolean verifyCode(String phone, String code) {
        if (phone == null || code == null) {
            return false;
        }
        return code.equals("123456");
    }

    public boolean resendCode(String phone) {
        if (phone == null) {
            return false;
        }
        // Simulate sending a verification code
        return true;
    }
}
