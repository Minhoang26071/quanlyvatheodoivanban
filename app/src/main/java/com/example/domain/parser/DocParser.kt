package com.example.domain.parser

import java.time.LocalDate
import java.time.format.DateTimeFormatter

data class ParsedFilenameInfo(
    val soHieu: String,
    val donViBanHanh: String,
    val ngayBanHanh: String, // yyyy-MM-dd
    val trichYeu: String,
    val loaiVanBan: String
)

object DocParser {

    val DOC_TYPES_MAP: Map<String, String> = mapOf(
        "CV" to "Công văn", "QĐ" to "Quyết định", "QD" to "Quyết định",
        "TT" to "Thông tư", "TTR" to "Tờ trình", "TTRINH" to "Tờ trình",
        "KH" to "Kế hoạch", "BC" to "Báo cáo", "TB" to "Thông báo",
        "HD" to "Hướng dẫn", "HĐ" to "Hướng dẫn", "NQ" to "Nghị quyết",
        "PA" to "Phương án", "CT" to "Chỉ thị", "GM" to "Giấy mời",
        "QC" to "Quy chế", "QĐINH" to "Quy định", "QĐNH" to "Quy định",
        "QDNH" to "Quy định", "TC" to "Thông cáo", "CTR" to "Chương trình",
        "ĐA" to "Đề án", "DA" to "Đề án", "BB" to "Biên bản",
        "HĐỒNG" to "Hợp đồng", "HDONG" to "Hợp đồng", "CĐ" to "Công điện",
        "CD" to "Công điện", "BGN" to "Bản ghi nhớ", "BTT" to "Bản thỏa thuận",
        "GUQ" to "Giấy ủy quyền", "GGT" to "Giấy giới thiệu", "GNP" to "Giấy nghỉ phép",
        "PG" to "Phiếu gửi", "PC" to "Phiếu chuyển", "PB" to "Phiếu báo",
        "THC" to "Thư công", "KL" to "Kết luận", "NĐ" to "Nghị định", "ND" to "Nghị định",
        "CONGVAN" to "Công văn", "QUYETDINH" to "Quyết định", "THONGTU" to "Thông tư",
        "TOTRINH" to "Tờ trình", "KEHOACH" to "Kế hoạch", "BAOCAO" to "Báo cáo",
        "THONGBAO" to "Thông báo", "HUONGDAN" to "Hướng dẫn", "NGHIQUYET" to "Nghị quyết",
        "PHUONGAN" to "Phương án", "CHITHI" to "Chỉ thị", "GIAYMOI" to "Giấy mời",
        "QUYCHE" to "Quy chế", "QUYDINH" to "Quy định", "THONGCAO" to "Thông cáo",
        "CHUONGTRINH" to "Chương trình", "DEAN" to "Đề án", "DUAN" to "Dự án",
        "BIENBAN" to "Biên bản", "HOPDONG" to "Hợp đồng", "CONGDIEN" to "Công điện",
        "NGHIDINH" to "Nghị định", "KETLUAN" to "Kết luận"
    )

    val DANH_SACH_LOAI_VB = listOf(
        "Biên bản", "Báo cáo", "Chỉ thị", "Chương trình", "Công văn",
        "Giấy mời", "Hướng dẫn", "Kế hoạch", "Nghị quyết", "Phương án",
        "Quy chế", "Quy định", "Quyết định", "Thông báo", "Tờ trình", "Đề án", "Nghị định"
    )

    val DON_VI_TRONG_NGANH = listOf(
        "Phòng Tham mưu(PV01)", "Phòng Hồ sơ(PV06)", "Phòng Tổ chức cán bộ(PX01)",
        "Phòng Công tác Đảng và công tác Chính trị(PX03)", "Thanh tra Công an Thành phố(PX05)",
        "Ủy ban kiểm tra(PX06)", "Văn phòng Cơ quan Cảnh sát điều tra(PC01)",
        "Phòng Cảnh sát hình sự(PC02)", "Phòng Cảnh sát kinh tế, tham nhũng và môi trường(PC03)",
        "Phòng Cảnh sát điều tra tội phạm về ma túy(PC04)", "Phòng Cảnh sát QLHC về TTXH(PC06)",
        "Phòng Cảnh sát PCCC & CNCH(PC07)", "Phòng Cảnh sát giao thông(PC08)",
        "Phòng Kỹ thuật hình sự(PC09)", "Phòng Cảnh sát THAHS và HTTP(PC10)",
        "Phòng Cảnh sát cơ động(PK02)", "Phòng An ninh đối ngoại(PA01)",
        "Phòng An ninh nội địa(PA02)", "Phòng An ninh chính trị nội bộ(PA03)",
        "Phòng An ninh kinh tế(PA04)", "Phòng ANM và phòng chống TPSDCNC(PA05)",
        "Phòng Kỹ thuật nghiệp vụ và ngoại tuyến(PA06)", "Phòng Quản lý xuất nhập cảnh(PA08)",
        "Phòng An ninh điều tra(PA09)", "Bệnh viện Công an thành phố(PH06)",
        "Phòng Hậu cần(PH10)",
        "Công an quận Ninh Kiều", "Công an quận Bình Thủy", "Công an quận Cái Răng",
        "Công an quận Ô Môn", "Công an quận Thốt Nốt", "Công an huyện Phong Điền",
        "Công an huyện Thới Lai", "Công an huyện Cờ Đỏ", "Công an huyện Vĩnh Thạnh",
        "Đội 1 - Tham mưu Tổng hợp", "Đội 2 - Hướng dẫn Kiểm tra",
        "Đội 3 - Văn thư - Lưu trữ & CNTT", "Đội 4 - Kế hoạch Tài chính",
        "Đội An ninh", "Đội Cảnh sát hình sự", "Đội Cảnh sát ĐTTP về kinh tế và ma túy",
        "Đội Cảnh sát QLHC về TTXH", "Đội Cảnh sát giao thông - trật tự",
        "Đội Cảnh sát PCCC và CNCH", "Đội Cảnh sát THAHS và HTTP", "Đội Tổng hợp",
        "Bộ Công an", "Văn phòng Bộ Công an (V01)",
        "Cục An ninh mạng và PCTP sử dụng CNC (A05)", "Cục Quản lý xuất nhập cảnh (A08)",
        "Cục Cảnh sát hình sự (C02)", "Cục Cảnh sát ĐTTP về tham nhũng, kinh tế, buôn lậu (C03)",
        "Cục Cảnh sát ĐTTP về ma túy (C04)", "Cục Cảnh sát QLHC về TTXH (C06)",
        "Cục Cảnh sát PCCC và CNCH (C07)", "Cục Cảnh sát giao thông (C08)"
    )

    val DON_VI_NGOAI_NGANH = listOf(
        "Thành ủy Cần Thơ", "Hội đồng nhân dân thành phố Cần Thơ", "Ủy ban nhân dân thành phố Cần Thơ",
        "Văn phòng Ủy ban nhân dân thành phố", "Trung tâm Phục vụ hành chính công",
        "Sở Khoa học và Công nghệ", "Sở Nội vụ", "Sở Tài chính",
        "Sở Nông nghiệp và Môi trường", "Sở Xây dựng", "Sở Y tế", "Sở Công thương",
        "Sở Văn hóa, Thể thao và Du lịch", "Sở Giáo dục và Đào tạo", "Sở Tư pháp",
        "Sở Ngoại vụ", "Sở Dân tộc và Tôn giáo", "Ban Quản lý các KCN",
        "Thanh tra thành phố", "Viện Kiểm sát nhân dân thành phố Cần Thơ", "Tòa án nhân dân thành phố Cần Thơ",
        "Cục Thi hành án dân sự", "Kho bạc Nhà nước Cần Thơ", "Ngân hàng Nhà nước chi nhánh Cần Thơ"
    )

    val ALL_STANDARD_UNITS: List<String> = DON_VI_TRONG_NGANH + DON_VI_NGOAI_NGANH

    private val MA_DON_VI_MAP: Map<String, String> = buildMap {
        val regex = Regex("\\((P[A-Z0-9]+)\\)")
        for (dv in DON_VI_TRONG_NGANH) {
            val match = regex.find(dv)
            if (match != null) {
                put(match.groupValues[1].uppercase(), dv)
            }
        }
    }

    private val ISO_FMT = DateTimeFormatter.ofPattern("yyyy-MM-dd")

    fun parseDateString(dateStr: String?): String? {
        if (dateStr.isNullOrBlank()) return null
        val s = dateStr.trim()
        if (s.length == 8 && s.all { it.isDigit() }) {
            for (fmt in listOf("ddMMyyyy", "yyyyMMdd")) {
                try {
                    val d = LocalDate.parse(s, DateTimeFormatter.ofPattern(fmt))
                    if (d.year in 1970..2099) return d.format(ISO_FMT)
                } catch (_: Exception) {
                }
            }
        }
        val formats = listOf(
            "d-M-yyyy", "yyyy-M-d", "d/M/yyyy", "yyyy/M/d",
            "d.M.yyyy", "yyyy.M.d", "dd-MM-yy", "dd/MM/yy"
        )
        for (fmt in formats) {
            try {
                val d = LocalDate.parse(s, DateTimeFormatter.ofPattern(fmt))
                if (d.year in 1970..2099) return d.format(ISO_FMT)
            } catch (_: Exception) {
            }
        }
        return null
    }

    private fun isLikelyUnit(token: String?): Boolean {
        if (token.isNullOrBlank()) return false
        val tClean = token.trim().uppercase()
        if (Regex("^(P[A-Z]\\d{2}|P[A-Z0-9]{3,4})$").matches(tClean)) return true
        val cqKeywords = setOf(
            "UBND", "BCA", "CATP", "HĐND", "HDND", "VP", "STC", "SXD", "SYT",
            "SNV", "VKS", "TAND", "CAND", "CAQ", "CAH", "CAP", "PCST", "TTCP",
            "TW", "C01", "C02", "C03", "C04", "A01", "A02", "A03", "A04", "V01",
            "BQP", "BGD", "BYT", "BNV", "BTP", "BTC", "NHNN", "KBNN"
        )
        if (tClean in cqKeywords) return true
        val tLower = token.trim().lowercase()
        val unitWords = listOf("phòng", "sở", "ban", "viện", "tòa", "cục", "chi cục", "ủy ban", "công an", "trung tâm", "ubnd")
        if (unitWords.any { tLower.contains(it) }) return true
        if (tClean[0].isLetter() && tClean.none { it.isDigit() }) return true
        return false
    }

    private fun isLikelyDocNumber(token: String?): Boolean {
        if (token.isNullOrBlank()) return false
        val t = token.trim()
        if (t.all { it.isDigit() }) return true
        if (Regex("^\\d+[/\\-A-Za-z0-9_]*$").matches(t)) return true
        return false
    }

    fun normalizeDocType(rawType: String?): String {
        if (rawType.isNullOrBlank()) return "Công văn"
        val cleaned = rawType.trim()
        DOC_TYPES_MAP[cleaned.uppercase()]?.let { return it }
        DANH_SACH_LOAI_VB.firstOrNull { it.equals(cleaned, ignoreCase = true) }?.let { return it }
        return cleaned
    }

    fun extractInfoFromFilename(filename: String, matchFullUnitName: Boolean = true): ParsedFilenameInfo {
        val baseName = filename.substringBeforeLast('.')
        val parts = baseName.split('_').map { it.trim() }.filter { it.isNotEmpty() }
        val todayStr = LocalDate.now().format(ISO_FMT)
        if (parts.isEmpty()) {
            return ParsedFilenameInfo("", "", todayStr, "[Cần phân loại] $filename", "Công văn")
        }

        val loaiVanBan = normalizeDocType(parts[0])
        var soHieu = ""
        var donViBh = ""
        var ngayBh = todayStr
        var trichYeu = baseName

        when {
            parts.size >= 5 -> {
                var dateIdx = -1
                var parsedDate: String? = parseDateString(parts[3])
                if (parsedDate != null) {
                    dateIdx = 3
                } else {
                    for (idx in 1 until minOf(parts.size, 5)) {
                        val cand = parseDateString(parts[idx])
                        if (cand != null) {
                            dateIdx = idx
                            parsedDate = cand
                            break
                        }
                    }
                }
                ngayBh = parsedDate ?: todayStr
                if (dateIdx == -1) dateIdx = 3

                if (dateIdx >= 3) {
                    val partA = parts[1]
                    val partB = parts[2]
                    val isSoA = isLikelyDocNumber(partA)
                    val isSoB = isLikelyDocNumber(partB)
                    val isUnitA = isLikelyUnit(partA)
                    val isUnitB = isLikelyUnit(partB)

                    when {
                        isSoA && !isSoB -> { soHieu = partA; donViBh = partB }
                        isSoB && !isSoA -> { soHieu = partB; donViBh = partA }
                        isUnitA && !isUnitB -> { donViBh = partA; soHieu = partB }
                        isUnitB && !isUnitA -> { donViBh = partB; soHieu = partA }
                        partA[0].isDigit() && !partB[0].isDigit() -> { soHieu = partA; donViBh = partB }
                        partB[0].isDigit() && !partA[0].isDigit() -> { soHieu = partB; donViBh = partA }
                        else -> { donViBh = partA; soHieu = partB }
                    }
                    trichYeu = if (parts.size > dateIdx + 1) parts.drop(dateIdx + 1).joinToString("_") else baseName
                } else {
                    val remaining = parts.drop(1).filterIndexed { idx, _ -> idx + 1 != dateIdx }
                    if (remaining.size >= 2) {
                        val p1 = remaining[0]
                        val p2 = remaining[1]
                        if (isLikelyDocNumber(p1) && !isLikelyDocNumber(p2)) {
                            soHieu = p1; donViBh = p2
                        } else {
                            donViBh = p1; soHieu = p2
                        }
                        trichYeu = if (remaining.size > 2) remaining.drop(2).joinToString("_") else baseName
                    } else {
                        donViBh = remaining.firstOrNull().orEmpty()
                    }
                }
            }
            parts.size == 4 -> {
                val p1 = parts[1]
                val p2 = parts[2]
                val p3 = parts[3]
                val p3Date = parseDateString(p3)
                if (p3Date != null) {
                    ngayBh = p3Date
                    trichYeu = "$loaiVanBan $p1 $p2"
                } else {
                    trichYeu = p3
                }
                if (isLikelyDocNumber(p1) && !isLikelyDocNumber(p2)) {
                    soHieu = p1; donViBh = p2
                } else {
                    donViBh = p1; soHieu = p2
                }
            }
            parts.size == 3 -> {
                val p1 = parts[1]
                val p2 = parts[2]
                if (isLikelyDocNumber(p1) && !isLikelyDocNumber(p2)) {
                    soHieu = p1; donViBh = p2
                } else {
                    donViBh = p1; soHieu = p2
                }
            }
            else -> {
                return ParsedFilenameInfo("", "", todayStr, "[Cần phân loại] $filename", loaiVanBan)
            }
        }

        if (matchFullUnitName && donViBh.isNotBlank()) {
            MA_DON_VI_MAP[donViBh.uppercase()]?.let { donViBh = it }
        }

        return ParsedFilenameInfo(
            soHieu = soHieu.trim(),
            donViBanHanh = donViBh.trim(),
            ngayBanHanh = ngayBh,
            trichYeu = trichYeu.trim(),
            loaiVanBan = loaiVanBan
        )
    }
}
