package com.example.domain.parser

import org.xmlpull.v1.XmlPullParser
import org.xmlpull.v1.XmlPullParserFactory
import java.io.InputStream
import java.io.StringReader
import java.util.zip.ZipInputStream

data class DetectedLegalMetadata(
    val code: String = "",
    val docType: String = "Văn bản",
    val title: String = "",
    val issuer: String = "",
    val signer: String = "",
    val issueDate: String = "",
    val effectiveDate: String = "",
    val replaces: List<String> = emptyList(),
    val effectivenessArticleNumber: String = "",
    val effectivenessArticleText: String = ""
)

data class ParsedLegalUnit(
    val unitType: String, // part, chapter, section, article, clause, point, preamble
    val unitNumber: String,
    val unitTitle: String,
    val parentOrder: Int?,
    val content: String,
    val fullPath: String,
    val orderIndex: Int
)

object LegalParser {

    private val RE_PART = Regex("^\\s*(PHẦN\\s+(?:THỨ\\s+[A-ZÀ-Ỹ]+|[IVXLCDM]+|[0-9]+))\\b[:.\\s]*(.*)", RegexOption.IGNORE_CASE)
    private val RE_CHAPTER = Regex("^\\s*(CHƯƠNG\\s+(?:[IVXLCDM]+|[0-9]+))\\b[:.\\s]*(.*)", RegexOption.IGNORE_CASE)
    private val RE_SECTION = Regex("^\\s*(MỤC\\s+(?:[0-9]+|[IVXLCDM]+))\\b[:.\\s]*(.*)", RegexOption.IGNORE_CASE)
    private val RE_ARTICLE = Regex("^\\s*(Điều\\s+[0-9]+[a-z]?)\\b[.:\\s]*(.*)", RegexOption.IGNORE_CASE)
    private val RE_CLAUSE = Regex("^\\s*([0-9]+)\\.\\s*(.*)", RegexOption.IGNORE_CASE)
    private val RE_POINT = Regex("^\\s*([a-zđ])\\)\\s*(.*)", RegexOption.IGNORE_CASE)
    private val RE_DOC_CODE = Regex("\\b([0-9]{1,4}/(?:[0-9]{4}/)?[A-ZĐ0-9\\-_]+)\\b", RegexOption.IGNORE_CASE)

    fun extractTextFromDocxStream(inputStream: InputStream): String {
        var xmlBytes: ByteArray? = null
        ZipInputStream(inputStream).use { zis ->
            var entry = zis.nextEntry
            while (entry != null) {
                if (entry.name == "word/document.xml") {
                    xmlBytes = zis.readBytes()
                    break
                }
                entry = zis.nextEntry
            }
        }
        val bytes = xmlBytes ?: throw IllegalArgumentException("Tệp không phải định dạng Word .docx hợp lệ.")
        val xmlText = bytes.toString(Charsets.UTF_8)
        val factory = XmlPullParserFactory.newInstance().apply { isNamespaceAware = true }
        val parser = factory.newPullParser()
        parser.setInput(StringReader(xmlText))

        val paragraphs = mutableListOf<String>()
        val currentPara = StringBuilder()
        var inParagraph = false
        var inText = false

        var eventType = parser.eventType
        while (eventType != XmlPullParser.END_DOCUMENT) {
            val name = parser.name ?: ""
            when (eventType) {
                XmlPullParser.START_TAG -> {
                    when (name) {
                        "p" -> {
                            inParagraph = true
                            currentPara.clear()
                        }
                        "t" -> inText = true
                        "tab" -> if (inParagraph) currentPara.append(' ')
                        "br" -> if (inParagraph) currentPara.append('\n')
                    }
                }
                XmlPullParser.TEXT -> {
                    if (inParagraph && inText) {
                        currentPara.append(parser.text ?: "")
                    }
                }
                XmlPullParser.END_TAG -> {
                    when (name) {
                        "t" -> inText = false
                        "p" -> {
                            if (inParagraph) {
                                val pText = currentPara.toString().trim()
                                if (pText.isNotEmpty()) paragraphs.add(pText)
                                inParagraph = false
                            }
                        }
                    }
                }
            }
            eventType = parser.next()
        }
        return VietnameseUtils.cleanText(paragraphs.joinToString("\n\n"))
    }

    fun detectMetadata(text: String): DetectedLegalMetadata {
        val allLines = text.split('\n').map { it.trim() }.filter { it.isNotEmpty() }
        val lines = allLines.take(35)

        var code = ""
        for (line in lines) {
            val m = Regex("(?:Số|Số\\s*:)\\s*([0-9]{1,4}/(?:[0-9]{4}/)?[A-ZĐ0-9\\-_]+)", RegexOption.IGNORE_CASE).find(line)
            if (m != null) {
                code = m.groupValues[1].trim()
                break
            } else if (code.isEmpty()) {
                val generic = RE_DOC_CODE.find(line)
                if (generic != null) code = generic.groupValues[1].trim()
            }
        }

        var docType = "Văn bản"
        outer@ for (line in lines) {
            for (dtype in VietnameseUtils.DOC_TYPES) {
                if (Regex("\\b${Regex.escape(dtype)}\\b", RegexOption.IGNORE_CASE).containsMatchIn(line)) {
                    docType = dtype
                    break@outer
                }
            }
        }

        var issuer = ""
        for (line in lines) {
            val cleaned = VietnameseUtils.cleanIssuerName(line)
            if (cleaned.isNotEmpty() && !line.contains("CỘNG HÒA", ignoreCase = true) && !line.contains("ĐỘC LẬP", ignoreCase = true)) {
                issuer = cleaned
                break
            }
        }

        var issueDate = ""
        val dateRegex = Regex("ngày\\s+([0-9]{1,2})\\s+tháng\\s+([0-9]{1,2})\\s+năm\\s+([0-9]{4})", RegexOption.IGNORE_CASE)
        for (line in lines) {
            val m = dateRegex.find(line)
            if (m != null) {
                val day = m.groupValues[1].toInt()
                val month = m.groupValues[2].toInt()
                val year = m.groupValues[3]
                issueDate = "$year-${month.toString().padStart(2, '0')}-${day.toString().padStart(2, '0')}"
                break
            }
        }

        var signer = ""
        val lastLines = allLines.takeLast(40).reversed()
        val signerRegex = Regex("\\b((?:Đại tướng|Thượng tướng|Trung tướng|Thiếu tướng|Thủ tướng|Phó Thủ tướng|Bộ trưởng|Thứ trưởng|Chủ tịch)\\s+[A-ZÀ-Ỹ][a-zà-ỹ]+(?:\\s+[A-ZÀ-Ỹ][a-zà-ỹ]+){1,3})\\b")
        for (line in lastLines) {
            val m = signerRegex.find(line)
            if (m != null) {
                signer = m.groupValues[1].trim()
                break
            }
        }

        var title = ""
        for (i in lines.indices) {
            val line = lines[i]
            if (Regex("^(Về việc|Quy định|Về quy định|Về quản lý|Về chính sách|Ban hành)", RegexOption.IGNORE_CASE).containsMatchIn(line)) {
                title = line
                if (i + 1 < lines.size && !lines[i + 1].startsWith("Chương") && !lines[i + 1].startsWith("Điều") && !lines[i + 1].startsWith("Căn cứ") && !lines[i + 1].startsWith("Số:")) {
                    title += " ${lines[i + 1]}"
                }
                break
            }
        }
        if (title.isEmpty() && code.isNotEmpty()) {
            title = "$docType số $code"
        }

        val units = parseLegalText(text)
        val eff = detectEffectivenessAndRelations(units)

        return DetectedLegalMetadata(
            code = code,
            docType = docType,
            title = title,
            issuer = issuer,
            signer = signer,
            issueDate = issueDate,
            effectiveDate = eff.first,
            replaces = eff.second,
            effectivenessArticleNumber = eff.third,
            effectivenessArticleText = eff.fourth
        )
    }

    data class EffectivenessQuad(
        val first: String,
        val second: List<String>,
        val third: String,
        val fourth: String
    )

    fun detectEffectivenessAndRelations(units: List<ParsedLegalUnit>): EffectivenessQuad {
        var effectiveDate = ""
        val replaces = mutableListOf<String>()
        var artNum = ""
        var artText = ""

        val targets = units.filter {
            it.unitType == "article" && (
                it.unitTitle.contains("hiệu lực", ignoreCase = true) ||
                    it.unitTitle.contains("thi hành", ignoreCase = true) ||
                    it.content.contains("hiệu lực thi hành", ignoreCase = true)
                )
        }

        for (art in targets) {
            val childClauses = units.filter { it.parentOrder == art.orderIndex }.map { it.content }
            val fullArtText = buildString {
                append(art.content)
                if (childClauses.isNotEmpty()) {
                    append("\n")
                    append(childClauses.joinToString("\n"))
                }
            }
            val effMatch = Regex("(?:kể\\s+từ|từ)\\s+ngày\\s+([0-9]{1,2})\\s+tháng\\s+([0-9]{1,2})\\s+năm\\s+([0-9]{4})", RegexOption.IGNORE_CASE).find(fullArtText)
            if (effMatch != null && effectiveDate.isEmpty()) {
                val d = effMatch.groupValues[1].toInt()
                val m = effMatch.groupValues[2].toInt()
                val y = effMatch.groupValues[3]
                effectiveDate = "$y-${m.toString().padStart(2, '0')}-${d.toString().padStart(2, '0')}"
                artNum = art.unitNumber
                artText = fullArtText.trim()
            }
            val codeMatches = Regex("(?:Thông tư|Nghị định|Quyết định|Luật)?\\s*(?:số)?\\s*([0-9]{1,4}/(?:[0-9]{4}/)?[A-ZĐ0-9\\-_]+)", RegexOption.IGNORE_CASE)
                .findAll(fullArtText)
            for (cm in codeMatches) {
                val cClean = cm.groupValues[1].trim()
                if (cClean.isNotEmpty() && cClean !in replaces && cClean != art.unitNumber) {
                    replaces.add(cClean)
                }
            }
        }
        return EffectivenessQuad(effectiveDate, replaces, artNum, artText)
    }

    fun parseLegalText(rawText: String): List<ParsedLegalUnit> {
        val text = VietnameseUtils.cleanText(rawText)
        if (text.isEmpty()) return emptyList()
        val rawLines = text.split('\n')

        val units = mutableListOf<ParsedLegalUnit>()
        var partOrder: Int? = null
        var chapterOrder: Int? = null
        var sectionOrder: Int? = null
        var articleOrder: Int? = null
        var clauseOrder: Int? = null

        var currentType: String? = null
        var currentNum = ""
        var currentTitle = ""
        var currentParent: Int? = null
        var currentFullPath = ""
        var currentOrder = 0
        val buffer = mutableListOf<String>()
        var orderCounter = 0

        fun finalizeCurrent() {
            if (currentType != null) {
                units.add(
                    ParsedLegalUnit(
                        unitType = currentType!!,
                        unitNumber = currentNum,
                        unitTitle = currentTitle,
                        parentOrder = currentParent,
                        content = buffer.joinToString("\n").trim(),
                        fullPath = currentFullPath,
                        orderIndex = currentOrder
                    )
                )
                currentType = null
                buffer.clear()
            }
        }

        fun buildPath(type: String, label: String): String {
            val parts = mutableListOf<String>()
            if (partOrder != null && type != "part") parts.add(units[partOrder!!].unitNumber)
            if (chapterOrder != null && type !in listOf("part", "chapter")) parts.add(units[chapterOrder!!].unitNumber)
            if (sectionOrder != null && type !in listOf("part", "chapter", "section")) parts.add(units[sectionOrder!!].unitNumber)
            if (articleOrder != null && type !in listOf("part", "chapter", "section", "article")) parts.add(units[articleOrder!!].unitNumber)
            parts.add(label)
            return parts.joinToString(" > ")
        }

        var i = 0
        while (i < rawLines.size) {
            val line = rawLines[i].trim()
            if (line.isEmpty()) {
                i++
                continue
            }

            val mPart = RE_PART.matchEntire(line)
            if (mPart != null) {
                finalizeCurrent()
                val num = mPart.groupValues[1].trim()
                var title = mPart.groupValues[2].trim()
                if (title.isEmpty() && i + 1 < rawLines.size && !RE_CHAPTER.matches(rawLines[i + 1]) && !RE_ARTICLE.matches(rawLines[i + 1])) {
                    i++
                    title = rawLines[i].trim()
                }
                currentType = "part"
                currentNum = num
                currentTitle = title
                currentParent = null
                currentFullPath = if (title.isNotEmpty()) "$num: $title" else num
                currentOrder = orderCounter
                buffer.add(line)
                partOrder = orderCounter
                chapterOrder = null
                sectionOrder = null
                articleOrder = null
                clauseOrder = null
                orderCounter++
                i++
                continue
            }

            val mChapter = RE_CHAPTER.matchEntire(line)
            if (mChapter != null) {
                finalizeCurrent()
                val num = mChapter.groupValues[1].trim()
                var title = mChapter.groupValues[2].trim()
                if (title.isEmpty() && i + 1 < rawLines.size && !RE_ARTICLE.matches(rawLines[i + 1]) && !RE_SECTION.matches(rawLines[i + 1])) {
                    i++
                    title = rawLines[i].trim()
                }
                currentType = "chapter"
                currentNum = num
                currentTitle = title
                currentParent = partOrder
                val basePath = buildPath("chapter", num)
                currentFullPath = if (title.isNotEmpty()) "$basePath - $title" else basePath
                currentOrder = orderCounter
                buffer.add(line)
                if (title.isNotEmpty() && title != line) buffer.add(title)
                chapterOrder = orderCounter
                sectionOrder = null
                articleOrder = null
                clauseOrder = null
                orderCounter++
                i++
                continue
            }

            val mSection = RE_SECTION.matchEntire(line)
            if (mSection != null) {
                finalizeCurrent()
                val num = mSection.groupValues[1].trim()
                var title = mSection.groupValues[2].trim()
                if (title.isEmpty() && i + 1 < rawLines.size && !RE_ARTICLE.matches(rawLines[i + 1])) {
                    i++
                    title = rawLines[i].trim()
                }
                currentType = "section"
                currentNum = num
                currentTitle = title
                currentParent = chapterOrder ?: partOrder
                currentFullPath = buildPath("section", num)
                currentOrder = orderCounter
                buffer.add(line)
                sectionOrder = orderCounter
                articleOrder = null
                clauseOrder = null
                orderCounter++
                i++
                continue
            }

            val mArticle = RE_ARTICLE.matchEntire(line)
            if (mArticle != null) {
                finalizeCurrent()
                val num = mArticle.groupValues[1].trim()
                var title = mArticle.groupValues[2].trim()
                if (title.isEmpty() && i + 1 < rawLines.size && !RE_CLAUSE.matches(rawLines[i + 1]) && !RE_ARTICLE.matches(rawLines[i + 1])) {
                    val nextL = rawLines[i + 1].trim()
                    if (nextL.length < 120) {
                        i++
                        title = nextL
                    }
                }
                currentType = "article"
                currentNum = num
                currentTitle = title
                currentParent = sectionOrder ?: chapterOrder ?: partOrder
                currentFullPath = buildPath("article", num)
                currentOrder = orderCounter
                buffer.add(line)
                articleOrder = orderCounter
                clauseOrder = null
                orderCounter++
                i++
                continue
            }

            val mClause = RE_CLAUSE.matchEntire(line)
            if (mClause != null && articleOrder != null) {
                finalizeCurrent()
                val num = "Khoản ${mClause.groupValues[1]}"
                currentType = "clause"
                currentNum = num
                currentTitle = ""
                currentParent = articleOrder
                currentFullPath = buildPath("clause", num)
                currentOrder = orderCounter
                buffer.add(line)
                clauseOrder = orderCounter
                orderCounter++
                i++
                continue
            }

            val mPoint = RE_POINT.matchEntire(line)
            if (mPoint != null && clauseOrder != null) {
                finalizeCurrent()
                val num = "Điểm ${mPoint.groupValues[1]}"
                currentType = "point"
                currentNum = num
                currentTitle = ""
                currentParent = clauseOrder
                currentFullPath = buildPath("point", num)
                currentOrder = orderCounter
                buffer.add(line)
                orderCounter++
                i++
                continue
            }

            if (currentType != null) {
                buffer.add(line)
            } else {
                currentType = "preamble"
                currentNum = "Căn cứ ban hành"
                currentTitle = "Phần mở đầu"
                currentParent = null
                currentFullPath = "Căn cứ ban hành & Mở đầu"
                currentOrder = orderCounter
                buffer.add(line)
                orderCounter++
            }
            i++
        }

        finalizeCurrent()
        return units
    }
}
