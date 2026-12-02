# Defense runbook

## Evidence

- Both production CLI modes completed all 1,000 published cases. All 2,000 solutions passed the independent v2 evaluator with explicit routes and zero remaining deficit. The corpus includes 331 easy, 330 medium, 330 hard and nine control cases across the four traffic periods.
- Greedy + Tabu Search reduced mean distance by **17.6%** (101.24 to 83.42 km). Mean makespan rose from **65.71 to 69.29 min**, a difference of **3.58 min**. Distance improved on 969 cases and tied on 31, using a tolerance of \(10^{-8}\) km. The selection objective was distance first, then makespan. Original Greedy was available as a fallback.
- The checkout’s 41 core tests, 17 optimization tests and 12 official benchmark tests passed. The browser displayed the verified closure case and started the animation with a matching route sheet, **4.90 km**, **8.0 min**, zero deficit and one logged reroute.
- The CSV and run metadata are the benchmark record for this defense. Earlier module handoff tables used during integration include a conflicting `easy_morning_s11` Tabu makespan. The verified end-to-end CLI result was **40.13 min** for the selected 17.61 km plan.

## Ten-minute speaking order

| Time | Lead | What to show |
|---|---|---|
| 0:00–1:45 | Arina | Define the problem, constraints, and how Greedy builds capacity-safe transfers. Slides 1–3. |
| 1:45–3:00 | Yulia | Explain relocation, reorder and swap moves, tabu memory, and why the candidates are replayed. Slide 3. |
| 3:00–4:00 | Damir | Explain traffic-aware directed routing and the admissible A* heuristic. Slides 3 and 5. |
| 4:00–6:15 | Daniyar | Run `sh demo/replay.sh`. Point out receipt at t=1, the van’s next junction at t=2 and the replacement path. Slide 5. |
| 6:15–9:30 | Roma | Play the verified routes, show the paired benchmark results and explain the distance/makespan trade-off. Slides 4–7. |
| 9:30–10:00 | Team | Summarize contributions and show the source link. Slide 8. |

Have the slide PDF, terminal and browser open before the defense. Preload the [fallback inputs](../demo/README.md#2-play-the-route) in case the live command is delayed. Keep five minutes free for questions after the 10-minute defense.

## Questions to prepare for

- **Why does makespan rise?** The final selector prioritizes distance. A shorter total route can concentrate work on one van and finish later. Every measured result still met its case’s deadline.
- **How do we know the road closure actually triggered replanning?** The simulator prints event delivery during the run, then prints the old and new paths at the reached junction. The evaluator separately verifies the driven path and final stock.
- **Is the solution optimal?** Tabu Search improves a feasible fixed-batch plan under a finite budget. A* chooses minimum-time legs, with distance as a tie-break. Global optimality is outside what the experiment measures.
- **What happens without a detour?** The simulator reports an incomplete candidate. The solver tries the other candidates where available. Mid-drive reassignment across vans is future work.

## Team actions before submission

1. Confirm the official team name, chosen English name spellings and any other-team functionality used. If the team has already submitted the combined allocations PDF, verify that it includes all five members and their IU emails. The slide deadline for that Telegram submission was **2 December at 19:00**.
2. Publish the approved source on the team’s **GitLab** and supply the GitLab project URL. The checkout currently points at GitHub. The draft includes that working location as a reference and flags the missing GitLab link. Follow the course requirement to keep the GitLab project private until the submission deadline, then make it public and verify external access.
3. Build the final PDF on the Mac after confirming the team name and link. From the repository root, run:

   ```bash
   swift defense/build_deck.swift "defense/TeamName.PDF" "TeamName" \
     "https://gitlab.example.edu/group/project"
   ```

   Replace both `TeamName` values and the example URL. One team member submits the final `TeamName.PDF` to Moodle before **3 December at 08:50**.
4. Check the defense room and slot by **10:30** on 3 December. Defenses start at **11:00**. Everyone attends in person unless officially excused. Rehearse once on the actual laptop and projector.

The course’s Week 14 deck, slides 15–19 and 21–25, defines the deadlines, submission requirements and prototype scope.
