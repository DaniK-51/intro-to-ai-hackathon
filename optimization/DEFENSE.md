# Для участника 5 — Optimization (Tabu Search)

## Суть для одного слайда

**Input:** feasible Greedy plan of fixed pickup–delivery pairs.

**Neighborhood:** relocate within one van, relocate across vans, swap two transfers.

**Score:** lexicographic (total distance, makespan), capacity / reachability / deadline as hard constraints.

**Tabu memory:** forbid restoring removed route adjacencies for five accepted moves; aspiration allows a strict new global best. The current solution may get worse; the best result is retained separately.

**Output:** up to five distinct candidate plans plus the independently checked original Greedy plan; the simulator and original evaluator select the best complete result.

## Иллюстрация одного хода (условные ID)

```text
BEFORE                        AFTER (relocate T2)
Van 0: [T1] -> [T2]           Van 0: [T1]
Van 1: [T3]                   Van 1: [T2] -> [T3]

T2 = pickup 4 at S2 -> drop 4 at S5
The entire pair is moved, not a single stop.
```

Пример конкретных тестовых чисел (синтетическая прямая): фургон 0 начинает в 0 км, фургон 1 в 10 км. T1 перевозит 4 самоката с 0 на 1 км, T2 — 4 с 10 на 11 км. Если оба задания выполняет фургон 0, общий пробег 11 км и makespan 11 мин (скорость условно 1 км/мин). Перенос T2 на фургон 1 даёт 2 км общего пробега и makespan 1 мин. Это **unit-тест, не результат реального городского benchmark**.

## Короткое объяснение на английском (около 40 секунд)

> Our optimizer uses Tabu Search from the course. It starts with a feasible Greedy plan, where each transfer is a complete pickup and delivery pair. We generate neighbors by moving a transfer within a route, moving it to another van, or swapping two transfers. We reject neighbors that exceed capacity, cannot be reached, or miss the estimated deadline. We minimize total distance first, and makespan second. Tabu memory prevents reversing recent moves for five iterations, but aspiration allows a new global best. We can temporarily accept a worse plan to escape local optima. The optimizer returns several candidates, which are simulated and evaluated together with the original Greedy plan.

## Pros & Cons

- Pros: fixed transfers preserve balance; hard capacity/deadline screening; deterministic seed and bounded budget; exploration beyond greedy local optima; route and path caching.
- Cons: only fixed transfer pairs; static estimates ignore future closures; sampled neighborhood and finite budget; no global optimality guarantee. The original Greedy is kept for fallback after actual evaluation.

## Возможные вопросы

**Why not only Hill Climbing?** It accepts only improving moves and may get stuck. Tabu Search can accept a temporary worsening and avoids immediate reversal using memory.

**How is capacity preserved?** Each transfer is indivisible, starts with an empty van and ends with an empty van. Its count must not exceed the assigned van's capacity.

**What if the best estimated solution becomes worse after a closure?** The optimizer returns several candidates; the simulation compares actual complete results, including the original Greedy.

**Does Tabu Search find the global optimum?** No, it is a bounded heuristic. We compare to a feasible baseline rather than claim optimality.

**What is your own implementation responsible for?** Only changing transfer order and van assignment, not generating transfers, road paths, closure events or final benchmark selection.

Для финальной презентации подставить результаты именно общей команды, после интеграции `allocation.py`, `routing.py`, `optimization.py`, `simulation.py` и исходного оценщика. CSV предварительной проверки относится только к планам остановок с маршрутизатором оценщика.
