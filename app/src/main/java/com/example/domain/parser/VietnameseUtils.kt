package com.example.domain.parser

import java.text.Normalizer

object VietnameseUtils {

    private val ACCENT_MAP = mapOf(
        'à' to 'a', 'á' to 'a', 'ả' to 'a', 'ã' to 'a', 'ạ' to 'a',
        'ă' to 'a', 'ằ' to 'a', 'ắ' to 'a', 'ẳ' to 'a', 'ẵ' to 'a', 'ặ' to 'a',
        'â' to 'a', 'ầ' to 'a', 'ấ' to 'a', 'ẩ' to 'a', 'ẫ' to 'a', 'ậ' to 'a',
        'đ' to 'd',
        'è' to 'e', 'é' to 'e', 'ẻ' to 'e', 'ẽ' to 'e', 'ẹ' to 'e',
        'ê' to 'e', 'ề' to 'e', 'ế' to 'e', 'ể' to 'e', 'ễ' to 'e', 'ệ' to 'e',
        'ì' to 'i', 'í' to 'i', 'ỉ' to 'i', 'ĩ' to 'i', 'ị' to 'i',
        'ò' to 'o', 'ó' to 'o', 'ỏ' to 'o', 'õ' to 'o', 'ọ' to 'o',
        'ô' to 'o', 'ồ' to 'o', 'ố' to 'o', 'ổ' to 'o', 'ỗ' to 'o', 'ộ' to 'o',
        'ơ' to 'o', 'ờ' to 'o', 'ớ' to 'o', 'ở' to 'o', 'ỡ' to 'o', 'ợ' to 'o',
        'ù' to 'u', 'ú' to 'u', 'ủ' to 'u', 'ũ' to 'u', 'ụ' to 'u',
        'ư' to 'u', 'ừ' to 'u', 'ứ' to 'u', 'ử' to 'u', 'ữ' to 'u', 'ự' to 'u',
        'ỳ' to 'y', 'ý' to 'y', 'ỷ' to 'y', 'ỹ' to 'y', 'ỵ' to 'y'
    )

    fun removeAccents(text: String?): String {
        if (text.isNullOrEmpty()) return ""
        val nfc = Normalizer.normalize(text, Normalizer.Form.NFC)
        val sb = StringBuilder(nfc.length)
        for (ch in nfc) {
            val lower = ch.lowercaseChar()
            val rep = ACCENT_MAP[lower]
            if (rep != null) {
                sb.append(if (ch.isUpperCase()) rep.uppercaseChar() else rep)
            } else {
                sb.append(ch)
            }
        }
        return sb.toString()
    }

    fun cleanText(text: String?): String {
        if (text.isNullOrBlank()) return ""
        return text
            .replace('\u00A0', ' ')
            .replace("\r\n", "\n")
            .replace("\r", "\n")
            .replace(Regex("\n{3,}"), "\n\n")
            .trim()
    }

    val DOC_TYPES = listOf(
        "Luật", "Bộ luật", "Nghị quyết", "Pháp lệnh", "Nghị định",
        "Thông tư", "Thông tư liên tịch", "Quyết định", "Chỉ thị",
        "Công văn", "Kế hoạch", "Quy chuẩn", "Văn bản hợp nhất"
    )

    private val STANDARDIZED_ISSUERS = listOf(
        "BỘ CÔNG AN" to "Bộ Công an",
        "BỘ QUỐC PHÒNG" to "Bộ Quốc phòng",
        "BỘ TƯ PHÁP" to "Bộ Tư pháp",
        "BỘ TÀI CHÍNH" to "Bộ Tài chính",
        "BỘ NỘI VỤ" to "Bộ Nội vụ",
        "BỘ NGOẠI GIAO" to "Bộ Ngoại giao",
        "BỘ KẾ HOẠCH VÀ ĐẦU TƯ" to "Bộ Kế hoạch và Đầu tư",
        "BỘ CÔNG THƯƠNG" to "Bộ Công Thương",
        "BỘ NÔNG NGHIỆP VÀ PHÁT TRIỂN NÔNG THÔN" to "Bộ Nông nghiệp và Phát triển nông thôn",
        "BỘ GIAO THÔNG VẬN TẢI" to "Bộ Giao thông vận tải",
        "BỘ XÂY DỰNG" to "Bộ Xây dựng",
        "BỘ TÀI NGUYÊN VÀ MÔI TRƯỜNG" to "Bộ Tài nguyên và Môi trường",
        "BỘ THÔNG TIN VÀ TRUYỀN THÔNG" to "Bộ Thông tin và Truyền thông",
        "BỘ LAO ĐỘNG - THƯƠNG BINH VÀ XÃ HỘI" to "Bộ Lao động - Thương binh và Xã hội",
        "BỘ LAO ĐỘNG, THƯƠNG BINH VÀ XÃ HỘI" to "Bộ Lao động - Thương binh và Xã hội",
        "BỘ VĂN HÓA, THỂ THAO VÀ DU LỊCH" to "Bộ Văn hóa, Thể thao và Du lịch",
        "BỘ KHOA HỌC VÀ CÔNG NGHỆ" to "Bộ Khoa học và Công nghệ",
        "BỘ GIÁO DỤC VÀ ĐÀO TẠO" to "Bộ Giáo dục và Đào tạo",
        "BỘ Y TẾ" to "Bộ Y tế",
        "NGÂN HÀNG NHÀ NƯỚC VIỆT NAM" to "Ngân hàng Nhà nước Việt Nam",
        "THANH TRA CHÍNH PHỦ" to "Thanh tra Chính phủ",
        "ỦY BAN THƯỜNG VỤ QUỐC HỘI" to "Ủy ban Thường vụ Quốc hội",
        "QUỐC HỘI" to "Quốc hội",
        "THỦ TƯỚNG CHÍNH PHỦ" to "Thủ tướng Chính phủ",
        "CHÍNH PHỦ" to "Chính phủ",
        "TÒA ÁN NHÂN DÂN TỐI CAO" to "Tòa án nhân dân tối cao",
        "VIỆN KIỂM SÁT NHÂN DÂN TỐI CAO" to "Viện kiểm sát nhân dân tối cao",
        "KIỂM TOÁN NHÀ NƯỚC" to "Kiểm toán Nhà nước"
    )

    val ISSUERS: List<String> = STANDARDIZED_ISSUERS.map { it.second }.distinct() +
        listOf("UBND Tỉnh / Thành phố", "HĐND Tỉnh / Thành phố")

    fun cleanIssuerName(rawText: String?): String {
        if (rawText.isNullOrBlank()) return ""
        val rawClean = rawText.trim()
        val upper = rawClean.uppercase()
        for ((pattern, cleanName) in STANDARDIZED_ISSUERS) {
            if (upper.contains(pattern)) return cleanName
        }
        var cleaned = rawClean
            .replace(Regex("CỘNG\\s+H[ÒO]A\\s+XÃ\\s+HỘI\\s+CHỦ\\s+NGHĨA\\s+VIỆT\\s+NAM.*", RegexOption.IGNORE_CASE), "")
            .replace(Regex("ĐỘC\\s+LẬP\\s*[-–—]\\s*TỰ\\s+DO\\s*[-–—]\\s*HẠNH\\s+PHÚC.*", RegexOption.IGNORE_CASE), "")
            .replace(Regex("Số\\s*:?.*", RegexOption.IGNORE_CASE), "")
            .trim(' ', '-', '–', '—', ':', ';', ',', '.')
        return cleaned.ifEmpty { rawClean }
    }

    fun parseDoMat(rawSoKyHieu: String?): Pair<String, String> {
        if (rawSoKyHieu.isNullOrBlank()) return "Không mật" to ""
        var raw = rawSoKyHieu.trim()
        if (raw.contains('\n')) {
            val lines = raw.split('\n').map { it.trim() }.filter { it.isNotEmpty() }
            raw = if (lines.size >= 2 && lines[0].uppercase() in listOf("A", "B", "C")) {
                "${lines[0]} ${lines[1]}"
            } else {
                lines.joinToString(" ")
            }
        }
        val m = Regex("^([ABCabc])[-.\\s]?(\\d+.*)$").matchEntire(raw)
        if (m != null) {
            val code = m.groupValues[1].uppercase()
            val clean = m.groupValues[2]
            val mapping = mapOf(
                "A" to "A - Tuyệt mật",
                "B" to "B - Tối mật",
                "C" to "C - Mật"
            )
            return (mapping[code] ?: "$code - Mật") to clean
        }
        return "Không mật" to raw
    }

    fun normalizeDocCode(code: String?): String {
        return (code ?: "").replace(Regex("[\\s/_-]+"), "").uppercase()
    }
}
