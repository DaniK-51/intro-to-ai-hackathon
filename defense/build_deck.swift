import AppKit
import PDFKit

let args = CommandLine.arguments
let output = args.count > 1 ? args[1] : "defense/Defense.pdf"
let team = args.count > 2 ? args[2] : nil
let sourceURL = args.count > 3 ? args[3] : nil
let github = "https://github.com/DaniK-51/intro-to-ai-hackathon"
if let sourceURL, URL(string: sourceURL)?.scheme != "https" {
    fatalError("Provide the team’s HTTPS repository URL.")
}

let page = CGRect(x: 0, y: 0, width: 960, height: 540)
var media = page
let pdf = CGContext(URL(fileURLWithPath: output) as CFURL, mediaBox: &media, nil)!
let paper = NSColor(srgbRed: 0.96, green: 0.98, blue: 0.97, alpha: 1)
let ink = NSColor(srgbRed: 0.08, green: 0.16, blue: 0.15, alpha: 1)
let muted = NSColor(srgbRed: 0.30, green: 0.39, blue: 0.37, alpha: 1)
let green = NSColor(srgbRed: 0.0, green: 0.39, blue: 0.27, alpha: 1)
let lime = NSColor(srgbRed: 0.78, green: 0.93, blue: 0.49, alpha: 1)
let line = NSColor(srgbRed: 0.83, green: 0.88, blue: 0.85, alpha: 1)

func box(_ x: CGFloat, _ top: CGFloat, _ w: CGFloat, _ h: CGFloat, _ color: NSColor) {
    pdf.setFillColor(color.cgColor)
    pdf.fill(CGRect(x: x, y: 540 - top - h, width: w, height: h))
}

@discardableResult
func text(_ value: String, _ x: CGFloat, _ top: CGFloat, _ w: CGFloat,
          _ size: CGFloat, _ weight: NSFont.Weight = .regular, _ color: NSColor = ink) -> CGFloat {
    let paragraph = NSMutableParagraphStyle()
    paragraph.lineSpacing = 4
    let attributed = NSAttributedString(string: value, attributes: [
        .font: NSFont.systemFont(ofSize: size, weight: weight),
        .foregroundColor: color,
        .paragraphStyle: paragraph
    ])
    let height = ceil(attributed.boundingRect(
        with: CGSize(width: w, height: 540), options: [.usesLineFragmentOrigin, .usesFontLeading]
    ).height) + 2
    precondition(top + height <= 540, "Text is outside the slide: \(value)")
    attributed.draw(with: CGRect(x: x, y: 540 - top - height, width: w, height: height),
                    options: [.usesLineFragmentOrigin, .usesFontLeading])
    return height
}

func slide(_ number: Int, _ chapter: String, _ title: String, _ body: () -> Void) {
    pdf.beginPDFPage(nil)
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = NSGraphicsContext(cgContext: pdf, flipped: false)
    box(0, 0, 960, 540, paper)
    box(54, 46, 26, 4, green)
    text(chapter.uppercased(), 92, 40, 740, 13, .semibold, green)
    text(title, 54, 75, 850, 44, .bold)
    body()
    box(54, 496, 852, 1, line)
    text("INTRODUCTION TO AI · HACKATHON", 54, 507, 500, 11, .semibold, muted)
    text(String(format: "%02d / 08", number), 850, 507, 68, 11, .semibold, muted)
    NSGraphicsContext.restoreGraphicsState()
    pdf.endPDFPage()
}

func block(_ heading: String, _ copy: String, _ x: CGFloat, _ y: CGFloat, _ width: CGFloat) {
    text(heading, x, y, width, 23, .bold, green)
    text(copy, x, y + 36, width, 19, .regular, ink)
}

func link(_ caption: String, _ url: String, _ top: CGFloat) {
    let height = text(caption, 54, top, 852, 16, .semibold, green)
    let target = URL(string: url)!
    pdf.setURL(target as CFURL, for: CGRect(x: 54, y: 540 - top - height, width: 852, height: height))
}

slide(1, team ?? "Shared mobility", "Smart scooter rebalancing") {
    text("Plan van transfers and adapt to road closures.", 54, 148, 800, 27, .regular, muted)
    box(54, 247, 852, 144, ink)
    text("17.6% less distance", 77, 262, 455, 44, .bold, lime)
    text("Mean distance across 1,000 paired cases", 79, 337, 445, 18, .regular, .white)
    text("1,000 / 1,000", 570, 271, 315, 34, .bold, .white)
    text("cases completed by each method", 571, 337, 309, 16, .regular, .white)
    text("Distance is the primary objective. Mean makespan rises by 3.58 minutes.", 54, 425, 852, 19, .medium, muted)
}

slide(2, "Problem", "The operational constraints") {
    block("Demand and stock", "Move scooters from surplus stations to deficit stations before the case deadline.", 54, 172, 370)
    block("Fleet capacity", "The published cases use 2–5 initially empty vans. Each can carry 10 scooters.", 489, 172, 408)
    block("Road graph", "Roads are directed. Travel time depends on the case’s traffic period. Events close individual directions.", 54, 315, 370)
    block("Success criteria", "Serve every stop, meet the stock targets, and finish with empty vans. Report total distance and last-van finish time.", 489, 315, 408)
}

slide(3, "Methodology", "Plan, replay, then select") {
    block("1  Greedy allocation", "Process large deficits first. Choose the source and van that finish the next delivery earliest. Keep pickup and delivery paired.", 54, 167, 257)
    block("2  Tabu Search", "Reorder, relocate or swap whole transfers. Short-term memory discourages reversing a move. Keep up to five candidates.", 351, 167, 258)
    block("3  A* routing", "Find fast paths with traffic-period weights and a geometric lower bound. On a closure, recompute from the next reached node.", 649, 167, 254)
    box(54, 369, 852, 78, line)
    text("Simulate Greedy and the candidates. Among complete plans, choose the shortest distance, with makespan breaking ties.",
         71, 381, 815, 20, .semibold)
}

slide(4, "Benchmark results", "Less driving, slightly later finish") {
    let rows = [
        ["Group", "Cases", "Mean km", "Mean makespan"],
        ["Easy", "331", "18.39 → 15.48", "24.99 → 25.41 min"],
        ["Medium", "330", "71.80 → 58.19", "61.83 → 64.79 min"],
        ["Hard", "330", "216.46 → 178.98", "112.10 → 119.55 min"],
        ["Control", "9", "2.96 → 2.96", "5.33 → 5.33 min"],
        ["All", "1,000", "101.24 → 83.42", "65.71 → 69.29 min"]
    ]
    for (index, row) in rows.enumerated() {
        let y = CGFloat(160 + 41 * index)
        if index == 0 || index == 5 { box(54, y - 4, 852, 37, index == 0 ? ink : line) }
        let color = index == 0 ? NSColor.white : ink
        let weight: NSFont.Weight = (index == 0 || index == 5) ? .bold : .regular
        for (i, label) in row.enumerated() {
            let origins: [CGFloat] = [66, 252, 390, 641]
            let widths: [CGFloat] = [175, 130, 239, 247]
            text(label, origins[i], y, widths[i], 20, weight, color)
        }
    }
    text("Greedy → Greedy + Tabu Search. All 2,000 runs complete. Same A*, simulator and explicit-edge evaluator.",
         54, 431, 852, 17, .medium, muted)
}

slide(5, "Live demonstration", "A closure while a van is moving") {
    text("Minute 1", 54, 140, 400, 21, .bold, green)
    text("X → D closes while v0 is on A → X. The van finishes the road it is on.",
         54, 170, 400, 18)
    text("Minute 2", 489, 140, 415, 21, .bold, green)
    text("v0 reaches X and replans via C to D. The driven A → X segment stays in the route.",
         489, 170, 415, 18)

    box(54, 226, 852, 63, ink)
    text("v0  ·  6 scooters  ·  A → X → C → D  ·  8 min  ·  3.40 km",
         71, 233, 811, 17, .medium, .white)
    text("v1  ·  6 scooters  ·  B → D  ·  3 min  ·  1.50 km",
         71, 260, 811, 17, .medium, .white)
    text("Official evaluator confirms completion, zero deficit, 8.0 min and 4.90 km.",
         54, 299, 852, 19, .bold, green)

    box(54, 337, 852, 146, line)
    text("Run from the repo root", 70, 348, 238, 17, .bold)
    text("sh demo/replay.sh", 70, 375, 238, 16, .medium)
    text("Open demo/visualizer.html", 70, 405, 238, 15, .medium)
    text("Load in order, then click Start", 314, 348, 575, 17, .bold)

    let files = [
        ("Case JSON", "benchmarks_v2/cases/edge_closure_detour.json"),
        ("Solution JSON", "/tmp/scooter-closure-demo/solution.json"),
        ("Reroute log", "/tmp/scooter-closure-demo/solution.json.reroutes.json")
    ]
    for (i, file) in files.enumerated() {
        let y = CGFloat(377 + 27 * i)
        text(file.0, 314, y, 117, 15, .semibold)
        text(file.1, 434, y, 456, 15)
    }
}

slide(6, "Pros & cons", "What the prototype proves") {
    block("Strengths", "Complete on all published cases.\n\nExplicit paths are independently validated.\n\nEach replan records the affected van, time, node and replacement path.", 54, 170, 390)
    block("Limits", "Tabu Search is heuristic. The initial transfer quantities are fixed.\n\nA* prioritizes time on each leg.\n\nA closure rebuilds the active leg. A missing detour can make the candidate incomplete.", 489, 170, 412)
}

slide(7, "Future work", "Planning under tighter deadlines") {
    block("Reassign during a disruption", "If a detour exhausts the remaining deadline, reassign unserved transfers between vans.", 54, 174, 397)
    block("Search beyond fixed batches", "Allow pickup quantities and delivery batches to change during optimization.", 489, 174, 404)
    block("Offer distance–time trade-offs", "Generate paths that trade time for distance and compare solutions under tighter makespan caps.", 54, 325, 397)
    block("Stress-test the solver", "Use held-out graphs, disconnected roads and larger fleets. Compare against exact small cases.", 489, 325, 404)
}

slide(8, "Contributions and source", "Team responsibilities") {
    let roles = [
        ("Arina", "Greedy allocation, transfer invariants, allocation tests"),
        ("Iuliana", "Tabu Search, neighborhood moves, candidate tests"),
        ("Damir", "A* routing, traffic weights, closure-aware path tests"),
        ("Daniyar", "Event simulation, replanning, integrated solver CLI"),
        ("Roman", "Benchmark suite, verified offline demo, defense materials")
    ]
    for (i, role) in roles.enumerated() {
        let y = CGFloat(158 + 37 * i)
        text(role.0, 54, y, 132, 20, .bold, green)
        text(role.1, 191, y, 716, 19, .regular)
    }
    text("Visualization by team SOS", 54, 365, 852, 17, .medium, muted)
    text("Benchmarks by team Всеmogущие", 54, 390, 852, 17, .medium, muted)
    link("Source code · " + (sourceURL ?? github), sourceURL ?? github, 435)
}

pdf.closePDF()
let document = PDFDocument(url: URL(fileURLWithPath: output))!
precondition(document.pageCount == 8)
print("Wrote \(document.pageCount) slides to \(output)")
