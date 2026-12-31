package laith.runtime

import android.content.Context
import android.content.Intent
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.platform.LocalContext
import java.io.PrintWriter
import java.io.StringWriter

internal const val RELOAD_LABEL = "Reload App"

/**
 * Installs the crash reporter and renders the app content unchanged.
 *
 * Compose does not allow try/catch around composable invocations, so uncaught
 * composition exceptions are handled at the Android thread boundary and shown
 * in the isolated CrashActivity process.
 */
@Composable
fun CrashOverlay(content: @Composable () -> Unit) {
    val context = LocalContext.current
    remember(context) {
        CrashReporter.install(context.applicationContext)
        true
    }
    content()
}

internal object CrashReporter {
    @Volatile
    private var appContext: Context? = null
    @Volatile
    private var installed = false

    @Synchronized
    fun install(context: Context) {
        appContext = context
        if (installed) return
        installed = true

        val previous = Thread.getDefaultUncaughtExceptionHandler()
        Thread.setDefaultUncaughtExceptionHandler { thread, throwable ->
            val currentContext = appContext
            if (currentContext != null) {
                try {
                    val intent = Intent(currentContext, CrashActivity::class.java)
                        .putExtra(CrashActivity.EXTRA_MESSAGE, throwable.message ?: "Unknown error")
                        .putExtra(CrashActivity.EXTRA_STACK_TRACE, stackTraceToString(throwable))
                        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK)
                    currentContext.startActivity(intent)
                } catch (_: Throwable) {
                    // Fall through to the default handler so the process still exits cleanly.
                }
            }
            previous?.uncaughtException(thread, throwable)
        }
    }
}

internal fun stackTraceToString(t: Throwable): String {
    val sw = StringWriter()
    val pw = PrintWriter(sw)
    t.printStackTrace(pw)
    pw.flush()
    return sw.toString()
}
