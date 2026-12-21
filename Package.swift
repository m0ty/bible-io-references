// swift-tools-version: 5.9
// The Swift package of BibleIO References. SwiftPM and the Swift Package Index
// read a manifest only at a repository's root, so this one points into
// packages/swift, where the sources, tests and documentation live.
import PackageDescription

let package = Package(
    name: "BibleIOReferences",
    products: [
        .library(name: "BibleIOReferences", targets: ["BibleIOReferences"])
    ],
    targets: [
        .target(
            name: "BibleIOReferences",
            path: "packages/swift/Sources/BibleIOReferences"
        ),
        .testTarget(
            name: "BibleIOReferencesTests",
            dependencies: ["BibleIOReferences"],
            path: "packages/swift/Tests/BibleIOReferencesTests"
        ),
        // Runs the cross-package parity corpus; see tools/parity/README.md.
        .executableTarget(
            name: "BibleIOReferencesParity",
            dependencies: ["BibleIOReferences"],
            path: "packages/swift/Tools/Parity"
        ),
    ]
)
