#!/bin/sh
# Run after compileDebugJavaWithJavac for the default dev.nxnative.android test launcher.
# Usage: sh run-pad-map-migration.sh <android.jar> <compiled launcher classpath>
set -eu
sdk_jar=${1:?Pass the Android SDK android.jar}
launcher_classes=${2:?Pass the launcher classpath from compileDebugJavaWithJavac}
test_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT

# The SDK Context constructor throws on the JVM. Prefs only needs this method.
cat > "$tmp/Context.java" <<'EOF'
package android.content;
public abstract class Context {
    public abstract SharedPreferences getSharedPreferences(String name, int mode);
}
EOF

javac -cp "$launcher_classes:$sdk_jar" -d "$tmp" "$tmp/Context.java" \
    "$test_dir/java/dev/nxnative/android/PadMapMigrationJvmTest.java"
java -cp "$tmp:$launcher_classes:$sdk_jar" dev.nxnative.android.PadMapMigrationJvmTest
