package laith.runtime

import android.app.Activity
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.os.Bundle
import android.view.ViewGroup
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView

class CrashActivity : Activity() {
    companion object {
        const val EXTRA_MESSAGE = "laith.crash.message"
        const val EXTRA_STACK_TRACE = "laith.crash.stack_trace"
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val message = intent.getStringExtra(EXTRA_MESSAGE) ?: "Unknown error"
        val stackTrace = intent.getStringExtra(EXTRA_STACK_TRACE) ?: ""
        val density = resources.displayMetrics.density
        fun dp(value: Int) = (value * density).toInt()

        val content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(16), dp(16), dp(16))
            setBackgroundColor(Color.rgb(26, 26, 46))
        }

        content.addView(TextView(this).apply {
            text = "CRASH"
            textSize = 28f
            setTextColor(Color.rgb(255, 68, 68))
            typeface = Typeface.DEFAULT_BOLD
        })

        content.addView(TextView(this).apply {
            text = message
            textSize = 16f
            setTextColor(Color.rgb(204, 204, 204))
            setPadding(0, dp(8), 0, dp(16))
        })

        content.addView(TextView(this).apply {
            text = stackTrace
            textSize = 10f
            setTextColor(Color.rgb(170, 170, 170))
            typeface = Typeface.MONOSPACE
            setTextIsSelectable(true)
        })

        content.addView(Button(this).apply {
            text = RELOAD_LABEL
            textSize = 18f
            setTextColor(Color.WHITE)
            setBackgroundColor(Color.rgb(255, 68, 68))
            setOnClickListener {
                val launch = packageManager.getLaunchIntentForPackage(packageName)
                if (launch != null) {
                    launch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK)
                    startActivity(launch)
                }
                finish()
            }
        }, LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT,
            ViewGroup.LayoutParams.WRAP_CONTENT
        ).apply {
            topMargin = dp(24)
        })

        val scroll = ScrollView(this).apply {
            addView(content, ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ))
        }
        setContentView(scroll)
    }
}
