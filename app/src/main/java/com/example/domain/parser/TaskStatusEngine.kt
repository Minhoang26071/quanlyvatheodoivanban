package com.example.domain.parser

import java.time.DayOfWeek
import java.time.LocalDate
import java.time.YearMonth
import java.time.temporal.ChronoUnit

data class TaskComputedStatus(
    val trangThai: String, // "Hoàn thành", "Trễ hạn", "Sắp hạn", "Trong hạn"
    val hanHienThi: String,
    val daysLeft: Long?
)

object TaskStatusEngine {

    fun parseTargetDate(
        thoiHan: String?,
        chuKy: String? = null,
        refDate: LocalDate = LocalDate.now()
    ): LocalDate? {
        val th = (thoiHan ?: "").trim()
        if (th.isEmpty()) return null
        var ck = (chuKy ?: "").trim().lowercase()
        val thLower = th.lowercase()

        if (ck.isEmpty() || ck in listOf("1 lần", "01 lần", "none")) {
            ck = when {
                "tuần" in thLower -> "hằng tuần"
                "tháng" in thLower && !Regex("\\d{1,2}/\\d{1,2}/\\d{4}").containsMatchIn(th) -> "hằng tháng"
                "quý" in thLower -> "hằng quý"
                "năm" in thLower && !Regex("\\d{4}").containsMatchIn(th) -> "hằng năm"
                else -> "01 lần"
            }
        }

        return when {
            "tuần" in ck -> {
                val weekdayMap = mapOf(
                    "thứ hai" to DayOfWeek.MONDAY, "thứ 2" to DayOfWeek.MONDAY,
                    "thứ ba" to DayOfWeek.TUESDAY, "thứ 3" to DayOfWeek.TUESDAY,
                    "thứ tư" to DayOfWeek.WEDNESDAY, "thứ 4" to DayOfWeek.WEDNESDAY,
                    "thứ năm" to DayOfWeek.THURSDAY, "thứ 5" to DayOfWeek.THURSDAY,
                    "thứ sáu" to DayOfWeek.FRIDAY, "thứ 6" to DayOfWeek.FRIDAY,
                    "thứ bảy" to DayOfWeek.SATURDAY, "thứ 7" to DayOfWeek.SATURDAY,
                    "chủ nhật" to DayOfWeek.SUNDAY, "cn" to DayOfWeek.SUNDAY
                )
                val targetDow = weekdayMap.entries.firstOrNull { it.key in thLower }?.value ?: DayOfWeek.FRIDAY
                val diff = targetDow.value - refDate.dayOfWeek.value
                refDate.plusDays(diff.toLong())
            }
            "tháng" in ck -> {
                val m = Regex("(?:ngày|trước\\s*ngày)?\\s*(\\d{1,2})").find(thLower)
                val dVal = (m?.groupValues?.get(1)?.toIntOrNull() ?: 15).coerceIn(1, 31)
                val maxD = YearMonth.of(refDate.year, refDate.month).lengthOfMonth()
                LocalDate.of(refDate.year, refDate.month, minOf(dVal, maxD))
            }
            "quý" in ck -> {
                val m = Regex("(?:ngày|trước\\s*ngày)?\\s*(\\d{1,2})").find(thLower)
                val dVal = (m?.groupValues?.get(1)?.toIntOrNull() ?: 20).coerceIn(1, 31)
                val qMonth = ((refDate.monthValue - 1) / 3 + 1) * 3
                val maxD = YearMonth.of(refDate.year, qMonth).lengthOfMonth()
                LocalDate.of(refDate.year, qMonth, minOf(dVal, maxD))
            }
            "năm" in ck -> {
                val m = Regex("(\\d{1,2})[/\\-](\\d{1,2})").find(th)
                val (dVal, mVal) = if (m != null) {
                    m.groupValues[1].toInt() to m.groupValues[2].toInt()
                } else {
                    val mSingle = Regex("ngày\\s*(\\d{1,2})").find(thLower)
                    (mSingle?.groupValues?.get(1)?.toIntOrNull() ?: 15) to 12
                }
                val safeMonth = mVal.coerceIn(1, 12)
                val maxD = YearMonth.of(refDate.year, safeMonth).lengthOfMonth()
                LocalDate.of(refDate.year, safeMonth, dVal.coerceIn(1, maxD))
            }
            else -> {
                val m1 = Regex("(\\d{1,2})[/\\-](\\d{1,2})[/\\-](\\d{4})").find(th)
                if (m1 != null) {
                    try {
                        return LocalDate.of(
                            m1.groupValues[3].toInt(),
                            m1.groupValues[2].toInt(),
                            m1.groupValues[1].toInt()
                        )
                    } catch (_: Exception) {
                    }
                }
                val m2 = Regex("(\\d{4})[/\\-](\\d{1,2})[/\\-](\\d{1,2})").find(th)
                if (m2 != null) {
                    try {
                        return LocalDate.of(
                            m2.groupValues[1].toInt(),
                            m2.groupValues[2].toInt(),
                            m2.groupValues[3].toInt()
                        )
                    } catch (_: Exception) {
                    }
                }
                null
            }
        }
    }

    fun computeStatus(
        thoiHan: String?,
        tienDo: String?,
        chuKy: String? = "01 Lần",
        today: LocalDate = LocalDate.now()
    ): TaskComputedStatus {
        val td = (tienDo ?: "Chưa thực hiện").trim()
        val th = (thoiHan ?: "").trim()
        val ck = (chuKy ?: "01 Lần").trim()

        if (td == "Đã thực hiện") {
            return TaskComputedStatus(
                trangThai = "Hoàn thành",
                hanHienThi = if (th.isNotEmpty()) "$th (Đã hoàn thành)" else "Đã hoàn thành",
                daysLeft = null
            )
        }
        if (th.isEmpty()) {
            return TaskComputedStatus(
                trangThai = "Trong hạn",
                hanHienThi = "Không hạn",
                daysLeft = null
            )
        }

        val dueDate = parseTargetDate(th, ck, today)
            ?: return TaskComputedStatus("Trong hạn", th, null)

        val diffDays = ChronoUnit.DAYS.between(today, dueDate)
        return when {
            diffDays < 0 -> TaskComputedStatus(
                trangThai = "Trễ hạn",
                hanHienThi = "$th [Trễ ${-diffDays} ngày]",
                daysLeft = diffDays
            )
            diffDays == 0L -> TaskComputedStatus(
                trangThai = "Sắp hạn",
                hanHienThi = "$th [Hôm nay đến hạn]",
                daysLeft = 0L
            )
            diffDays in 1..5 -> TaskComputedStatus(
                trangThai = "Sắp hạn",
                hanHienThi = "$th [Còn $diffDays ngày]",
                daysLeft = diffDays
            )
            else -> TaskComputedStatus(
                trangThai = "Trong hạn",
                hanHienThi = "$th [Còn $diffDays ngày]",
                daysLeft = diffDays
            )
        }
    }
}
