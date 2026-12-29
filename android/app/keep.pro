# the library for the internet way is reached from native code by name
-keep class com.sun.jna.** { *; }
-keep class computer.iroh.** { *; }
-dontwarn java.awt.**
# started from outside by name
-keep class io.github.knit.Helper { public static void main(java.lang.String[]); }
