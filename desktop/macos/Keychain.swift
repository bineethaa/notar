import Foundation
import Security

// Only the account digest is passed in argv. Values travel over anonymous pipes.
guard CommandLine.arguments.count == 3 else { exit(2) }
let account = CommandLine.arguments[2]
let query: [String: Any] = [kSecClass as String: kSecClassGenericPassword,
    kSecAttrService as String: "local.notar.providers", kSecAttrAccount as String: account]
var status: OSStatus
switch CommandLine.arguments[1] {
case "get":
    var request = query
    request[kSecReturnData as String] = true
    var result: CFTypeRef?
    status = SecItemCopyMatching(request as CFDictionary, &result)
    if let bytes = result as? Data { FileHandle.standardOutput.write(bytes) }
case "set":
    let secret = FileHandle.standardInput.readDataToEndOfFile()
    guard !secret.isEmpty else { exit(2) }
    let attrs = [kSecValueData as String: secret]
    status = SecItemUpdate(query as CFDictionary, attrs as CFDictionary)
    if status == errSecItemNotFound {
        var entry = query
        entry[kSecValueData as String] = secret
        entry[kSecAttrAccessible as String] = kSecAttrAccessibleWhenUnlockedThisDeviceOnly
        status = SecItemAdd(entry as CFDictionary, nil)
    }
case "delete":
    status = SecItemDelete(query as CFDictionary)
    if status == errSecItemNotFound { status = errSecSuccess }
default: exit(2)
}
if status == errSecItemNotFound { exit(3) }
exit(status == errSecSuccess ? 0 : 1)
