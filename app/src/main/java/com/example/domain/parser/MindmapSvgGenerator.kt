package com.example.domain.parser

import com.example.data.local.LegalDocumentEntity
import com.example.data.local.LegalUnitEntity

data class MindmapBranchColor(
    val strokeHex: String,
    val bgHex: String,
    val textHex: String,
    val badgeHex: String,
    val strokeColorLong: Long,
    val bgColorLong: Long,
    val textColorLong: Long,
    val badgeColorLong: Long
)

data class MindmapArticleNode(
    val id: String,
    val unitId: Long,
    val number: String,
    val title: String,
    val contentPreview: String,
    val fullContent: String,
    val clauseCount: Int
)

data class MindmapChapterNode(
    val id: String,
    val number: String,
    val title: String,
    val articles: List<MindmapArticleNode>,
    val color: MindmapBranchColor
)

data class MindmapTree(
    val code: String,
    val title: String,
    val docType: String,
    val chapters: List<MindmapChapterNode>
)

object MindmapSvgGenerator {

    val BRANCH_COLORS = listOf(
        MindmapBranchColor("#2563EB", "#EFF6FF", "#1E40AF", "#3B82F6", 0xFF2563EB, 0xFFEFF6FF, 0xFF1E40AF, 0xFF3B82F6),
        MindmapBranchColor("#059669", "#ECFDF5", "#065F46", "#10B981", 0xFF059669, 0xFFECFDF5, 0xFF065F46, 0xFF10B981),
        MindmapBranchColor("#7C3AED", "#F5F3FF", "#5B21B6", "#8B5CF6", 0xFF7C3AED, 0xFFF5F3FF, 0xFF5B21B6, 0xFF8B5CF6),
        MindmapBranchColor("#D97706", "#FFFBEB", "#92400E", "#F59E0B", 0xFFD97706, 0xFFFFFBEB, 0xFF92400E, 0xFFF59E0B),
        MindmapBranchColor("#E11D48", "#FFF1F2", "#9F1239", "#F43F5E", 0xFFE11D48, 0xFFFFF1F2, 0xFF9F1239, 0xFFF43F5E),
        MindmapBranchColor("#0891B2", "#ECFEFF", "#155E75", "#06B6D4", 0xFF0891B2, 0xFFECFEFF, 0xFF155E75, 0xFF06B6D4),
        MindmapBranchColor("#4F46E5", "#EEF2FF", "#3730A3", "#6366F1", 0xFF4F46E5, 0xFFEEF2FF, 0xFF3730A3, 0xFF6366F1),
        MindmapBranchColor("#65A30D", "#F7FEE7", "#3F6212", "#84CC16", 0xFF65A30D, 0xFFF7FEE7, 0xFF3F6212, 0xFF84CC16)
    )

    fun buildTree(units: List<LegalUnitEntity>, doc: LegalDocumentEntity): MindmapTree {
        val chapters = mutableListOf<MindmapChapterNode>()
        var currentChapterTitle = ""
        var currentChapterNumber = ""
        val currentArticles = mutableListOf<MindmapArticleNode>()
        val orphanArticles = mutableListOf<MindmapArticleNode>()

        fun flushChapter() {
            if (currentChapterNumber.isNotEmpty()) {
                val color = BRANCH_COLORS[chapters.size % BRANCH_COLORS.size]
                chapters.add(
                    MindmapChapterNode(
                        id = "chap_${chapters.size}",
                        number = currentChapterNumber,
                        title = currentChapterTitle.ifEmpty { currentChapterNumber },
                        articles = currentArticles.toList(),
                        color = color
                    )
                )
                currentArticles.clear()
            }
        }

        val clauseCounts = mutableMapOf<Int, Int>()
        for (u in units) {
            if (u.unit_type == "clause" && u.parent_order != null) {
                clauseCounts[u.parent_order] = (clauseCounts[u.parent_order] ?: 0) + 1
            }
        }

        for (u in units) {
            when (u.unit_type) {
                "chapter", "part" -> {
                    flushChapter()
                    currentChapterNumber = u.unit_number
                    currentChapterTitle = u.unit_title.ifEmpty { u.unit_number }
                }
                "article" -> {
                    val node = MindmapArticleNode(
                        id = "art_${u.order_index}",
                        unitId = u.id,
                        number = u.unit_number,
                        title = u.unit_title.ifEmpty { u.unit_number },
                        contentPreview = u.content.take(120),
                        fullContent = u.content,
                        clauseCount = clauseCounts[u.order_index] ?: 0
                    )
                    if (currentChapterNumber.isNotEmpty()) {
                        currentArticles.add(node)
                    } else {
                        orphanArticles.add(node)
                    }
                }
            }
        }
        flushChapter()

        if (orphanArticles.isNotEmpty()) {
            val color = BRANCH_COLORS[chapters.size % BRANCH_COLORS.size]
            chapters.add(
                0,
                MindmapChapterNode(
                    id = "group_general",
                    number = "Các điều khoản",
                    title = "Nội dung quy định",
                    articles = orphanArticles,
                    color = color
                )
            )
        }

        return MindmapTree(
            code = doc.code.ifEmpty { "VĂN BẢN" },
            title = doc.title.ifEmpty { "Sơ đồ cấu trúc văn bản" },
            docType = doc.doc_type.ifEmpty { "Văn bản" },
            chapters = chapters
        )
    }

    private fun escapeXml(s: String): String = s
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("\"", "&quot;")

    fun generateSvg(units: List<LegalUnitEntity>, doc: LegalDocumentEntity): String {
        val tree = buildTree(units, doc)
        if (tree.chapters.isEmpty()) {
            return """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 200"><rect width="100%" height="100%" fill="#f8fafc"/><text x="400" y="105" text-anchor="middle" fill="#64748b">Chưa có dữ liệu cấu trúc Điều/Khoản để sinh Mindmap.</text></svg>"""
        }

        val rootW = 300f; val rootH = 90f
        val chapW = 320f; val chapH = 65f
        val artW = 380f; val artH = 55f
        val xRoot = 60f
        val xChap = xRoot + rootW + 120f
        val xArt = xChap + chapW + 120f
        val rowGap = 18f

        var currentY = 60f
        val sb = StringBuilder()
        val connectors = StringBuilder()
        val nodes = StringBuilder()

        data class ChapPos(val chap: MindmapChapterNode, val y: Float)
        val chapPositions = mutableListOf<ChapPos>()

        for (chap in tree.chapters) {
            val startY = currentY
            if (chap.articles.isEmpty()) {
                currentY += chapH + rowGap
            } else {
                for (art in chap.articles) {
                    val artY = currentY
                    nodes.append(
                        """<g><rect x="$xArt" y="$artY" width="$artW" height="$artH" rx="8" fill="#ffffff" stroke="${chap.color.strokeHex}" stroke-width="1.2"/>""" +
                            """<rect x="$xArt" y="$artY" width="6" height="$artH" rx="3" fill="${chap.color.strokeHex}"/>""" +
                            """<text x="${xArt + 18}" y="${artY + 22}" font-size="12" font-weight="700" fill="${chap.color.textHex}">${escapeXml(art.number)}</text>""" +
                            """<text x="${xArt + 85}" y="${artY + 22}" font-size="12" fill="#334155">${escapeXml(art.title.take(38))}</text>""" +
                            """<text x="${xArt + 18}" y="${artY + 42}" font-size="11" fill="#64748b">Quy định chi tiết${if (art.clauseCount > 0) " • ${art.clauseCount} khoản" else ""}</text></g>"""
                    )
                    currentY += artH + rowGap
                }
            }
            val endY = currentY - rowGap
            val chapY = (startY + endY) / 2f - (chapH / 2f)
            chapPositions.add(ChapPos(chap, chapY))

            var artCursorY = startY
            for (art in chap.articles) {
                val x1 = xChap + chapW
                val y1 = chapY + chapH / 2f
                val x2 = xArt
                val y2 = artCursorY + artH / 2f
                val cx1 = x1 + (x2 - x1) * 0.55f
                val cx2 = x1 + (x2 - x1) * 0.45f
                connectors.append("""<path d="M $x1 $y1 C $cx1 $y1, $cx2 $y2, $x2 $y2" fill="none" stroke="${chap.color.strokeHex}" stroke-width="2" stroke-opacity="0.65"/>""")
                artCursorY += artH + rowGap
            }
        }

        val totalH = maxOf(currentY + 80f, 500f)
        val totalW = xArt + artW + 100f
        val yRoot = totalH / 2f - rootH / 2f

        for ((chap, chapY) in chapPositions) {
            val x1 = xRoot + rootW
            val y1 = yRoot + rootH / 2f
            val x2 = xChap
            val y2 = chapY + chapH / 2f
            val cx1 = x1 + (x2 - x1) * 0.55f
            val cx2 = x1 + (x2 - x1) * 0.45f
            connectors.append("""<path d="M $x1 $y1 C $cx1 $y1, $cx2 $y2, $x2 $y2" fill="none" stroke="${chap.color.strokeHex}" stroke-width="3" stroke-opacity="0.65"/>""")
            nodes.append(
                """<g><rect x="$xChap" y="$chapY" width="$chapW" height="$chapH" rx="10" fill="${chap.color.bgHex}" stroke="${chap.color.strokeHex}" stroke-width="2"/>""" +
                    """<text x="${xChap + 14}" y="${chapY + 25}" font-size="12" font-weight="700" fill="${chap.color.textHex}">${escapeXml(chap.number)}</text>""" +
                    """<text x="${xChap + 14}" y="${chapY + 46}" font-size="12" fill="${chap.color.textHex}">${escapeXml(chap.title.take(40))}</text></g>"""
            )
        }

        nodes.append(
            """<g><rect x="$xRoot" y="$yRoot" width="$rootW" height="$rootH" rx="14" fill="#134E2C"/>""" +
                """<text x="${xRoot + 18}" y="${yRoot + 28}" font-size="12" font-weight="700" fill="#93C5FD">${escapeXml(tree.docType.uppercase())} • ${escapeXml(tree.code)}</text>""" +
                """<text x="${xRoot + 18}" y="${yRoot + 56}" font-size="13" font-weight="600" fill="#FFFFFF">${escapeXml(tree.title.take(38))}</text></g>"""
        )

        sb.append("""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 $totalW $totalH" width="$totalW" height="$totalH" style="background:#f8fafc;font-family:sans-serif;">""")
        sb.append(connectors)
        sb.append(nodes)
        sb.append("</svg>")
        return sb.toString()
    }
}
