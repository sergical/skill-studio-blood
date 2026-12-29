// Three calls to the Mac's keychain. Each answers Apple's status code; 0 is success.
#import <Foundation/Foundation.h>
#import <Security/Security.h>

static NSMutableDictionary *item(const uint8_t *name, size_t len) {
    NSString *service = [[NSString alloc] initWithBytes:name length:len encoding:NSUTF8StringEncoding];
    return [@{(id)kSecClass: (id)kSecClassGenericPassword, (id)kSecAttrService: service, (id)kSecAttrAccount: @"probe"} mutableCopy];
}

int32_t probe_keychain_put(const uint8_t *name, size_t name_len, const uint8_t *value, size_t len) {
    @autoreleasepool {
        NSMutableDictionary *q = item(name, name_len);
        q[(id)kSecValueData] = [NSData dataWithBytes:value length:len];
        return SecItemAdd((CFDictionaryRef)q, NULL);
    }
}

int32_t probe_keychain_get(const uint8_t *name, size_t name_len, uint8_t *out, size_t cap, uint64_t *len) {
    @autoreleasepool {
        NSMutableDictionary *q = item(name, name_len);
        q[(id)kSecReturnData] = @YES;
        CFTypeRef found = NULL;
        OSStatus st = SecItemCopyMatching((CFDictionaryRef)q, &found);
        if (st != errSecSuccess) return st;
        NSData *data = CFBridgingRelease(found);
        *len = data.length;
        if (data.length <= cap) memcpy(out, data.bytes, data.length);
        return st;
    }
}

int32_t probe_keychain_delete(const uint8_t *name, size_t name_len) {
    @autoreleasepool { return SecItemDelete((CFDictionaryRef)item(name, name_len)); }
}
