// The one kind of signature that both updaters use (Ed25519), by Apple's CryptoKit.
//     swift ship/ed25519.swift new PATH                     a throwaway key for tests, as PATH.key and PATH.pub
//     swift ship/ed25519.swift check KEY SIGNATURE FILE     ends with 0 if SIGNATURE of FILE is from KEY; both in base64
import CryptoKit
import Foundation

let words = CommandLine.arguments.dropFirst().map(\.self)
switch words.first {
case "new" where words.count == 2:
    let key = Curve25519.Signing.PrivateKey()
    try key.rawRepresentation.base64EncodedString().write(toFile: words[1] + ".key", atomically: true, encoding: .utf8)
    try key.publicKey.rawRepresentation.base64EncodedString().write(toFile: words[1] + ".pub", atomically: true, encoding: .utf8)
case "check" where words.count == 4:
    guard let key = Data(base64Encoded: words[1]), let signature = Data(base64Encoded: words[2]) else { exit(1) }
    let file = try Data(contentsOf: URL(filePath: words[3]))
    exit(try Curve25519.Signing.PublicKey(rawRepresentation: key).isValidSignature(signature, for: file) ? 0 : 1)
default:
    print("ed25519.swift new PATH, or check KEY SIGNATURE FILE")
    exit(2)
}
