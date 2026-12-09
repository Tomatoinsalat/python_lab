```text
--------------v0 (cProfile)-------------
         20001874 function calls (20001873 primitive calls) in 18.243 seconds

   Ordered by: internal time
   List reduced from 122 to 15 due to restriction <15>

   ncalls  tottime  percall  cumtime  percall filename:lineno(function)
        1   11.574   11.574   18.242   18.242 src/lab2/main.py:5(main)
  9999589    3.487    0.000    3.487    0.000 /Users/user/Documents/python_lab/lab2/src/lab2/stats.py:14(update)
 10000000    3.180    0.000    3.180    0.000 {method 'split' of 'bytes' objects}
      411    0.001    0.000    0.001    0.000 /Users/user/Documents/python_lab/lab2/src/lab2/stats.py:52(__repr__)
      411    0.000    0.000    0.000    0.000 {built-in method builtins.print}
```

По cProfile видно, что почти все время уходит на цикл в main, 10 млн вызовов StationStats.update и split(b";").

```text
--------------v1-------------
Timer unit: 1e-09 s

Total time: 6.30141 s
File: /Users/user/Documents/python_lab/lab2/versions/v1/main.py
Function: main at line 6

Line #      Hits         Time  Per Hit   % Time  Line Contents
==============================================================
     6                                           def main() -> None:
     7         1       2000.0   2000.0      0.0      if len(sys.argv) < 2:
     8                                                   sys.exit(1)
     9                                           
    10         1       1000.0   1000.0      0.0      stations: dict[bytes, StationStats] = {}
    11         1       1000.0   1000.0      0.0      get_station = stations.get
    12         1       1000.0   1000.0      0.0      file_path = sys.argv[1]
    13         1          0.0      0.0      0.0      to_float = float
    14                                           
    15         1          0.0      0.0      0.0      try:
    16         2      84000.0  42000.0      0.0          with open(file_path, "rb", buffering=4 * 1024 * 1024) as file:
    17   1000001  657138000.0    657.1     10.4              for line in file:
    18   1000000  772883000.0    772.9     12.3                  name, degrees = line.split(b";")
    19   1000000  650910000.0    650.9     10.3                  val = to_float(degrees)
    20                                           
    21   1000000  806417000.0    806.4     12.8                  st = get_station(name)
    22   1000000  516544000.0    516.5      8.2                  if st is None:
    23       411    1607000.0   3910.0      0.0                      stations[name] = StationStats(val)
    24                                                           else:
    25    999589 2893924000.0   2895.1     45.9                      st.update(val)
    26                                               except OSError:
    27                                                   sys.exit(1)
    28                                           
    29         1    1864000.0 1.86e+06      0.0      output = [f"{key.decode('utf-8')};{stations[key]}\n" for key in sorted(stations)]
    30         1      36000.0  36000.0      0.0      sys.stdout.write("".join(output))

--------------v2-------------
Timer unit: 1e-09 s

Total time: 5.57546 s
File: /Users/user/Documents/python_lab/lab2/versions/v2/main.py
Function: main at line 16

Line #      Hits         Time  Per Hit   % Time  Line Contents
==============================================================
    16                                           def main() -> None:
    17         1       2000.0   2000.0      0.0      if len(sys.argv) < 2:
    18                                                   sys.exit(1)
    19                                           
    20         1       1000.0   1000.0      0.0      stations: dict[bytes, StationStats] = {}
    21         1       1000.0   1000.0      0.0      get_station = stations.get
    22         1    5311000.0 5.31e+06      0.1      temp_map = build_temp_map()
    23         1       3000.0   3000.0      0.0      file_path = sys.argv[1]
    24                                           
    25         1          0.0      0.0      0.0      try:
    26         2     118000.0  59000.0      0.0          with open(file_path, "rb", buffering=4 * 1024 * 1024) as file:
    27   1000001  584544000.0    584.5     10.5              for line in file:
    28   1000000  643867000.0    643.9     11.5                  name, degrees = line.split(b";")
    29   1000000  715489000.0    715.5     12.8                  val = temp_map[degrees]
    30                                           
    31   1000000  675615000.0    675.6     12.1                  st = get_station(name)
    32   1000000  475828000.0    475.8      8.5                  if st is None:
    33       411    1327000.0   3228.7      0.0                      stations[name] = StationStats(val)
    34                                                           else:
    35    999589 2471274000.0   2472.3     44.3                      st.update(val)
    36                                               except OSError:
    37                                                   sys.exit(1)
    38                                           
    39         1    2032000.0 2.03e+06      0.0      output = [f"{key.decode('utf-8')};{stations[key]}\n" for key in sorted(stations)]
    40         1      48000.0  48000.0      0.0      sys.stdout.write("".join(output))

--------------v3-------------
Timer unit: 1e-09 s

Total time: 4.23908 s
File: /Users/user/Documents/python_lab/lab2/versions/v3/main.py
Function: main at line 19

Line #      Hits         Time  Per Hit   % Time  Line Contents
==============================================================
    19                                           def main() -> None:
    20         1       3000.0   3000.0      0.0      if len(sys.argv) < 2:
    21                                                   sys.exit(1)
    22                                           
    23         1          0.0      0.0      0.0      stations: dict[bytes, StationStats] = {}
    24         1       1000.0   1000.0      0.0      buckets: dict[bytes, list[float]] = {}
    25         1          0.0      0.0      0.0      appends: dict[bytes, Callable[[float], None]] = {}
    26         1    6009000.0 6.01e+06      0.1      temp_map = build_temp_map()
    27         1       8000.0   8000.0      0.0      from_values = StationStats.from_values
    28         1       3000.0   3000.0      0.0      file_path = sys.argv[1]
    29                                           
    30         1       1000.0   1000.0      0.0      try:
    31         2     151000.0  75500.0      0.0          with open(file_path, "rb", buffering=4 * 1024 * 1024) as file:
    32         1       2000.0   2000.0      0.0              readlines = file.readlines
    33         3       3000.0   1000.0      0.0              while True:
    34         3  119305000.0 3.98e+07      2.8                  lines = readlines(CHUNK_BYTES)
    35         3      10000.0   3333.3      0.0                  if not lines:
    36         1          0.0      0.0      0.0                      break
    37   1000002  579852000.0    579.9     13.7                  for line in lines:
    38   1000000  875848000.0    875.8     20.7                      name, degrees = line.split(b";")
    39   1000000  938415000.0    938.4     22.1                      val = temp_map[degrees]
    40   1000000  586901000.0    586.9     13.8                      try:
    41   1000000 1047200000.0   1047.2     24.7                          appends[name](val)
    42       411     333000.0    810.2      0.0                      except KeyError:
    43       411     257000.0    625.3      0.0                          lst = [val]
    44       411     358000.0    871.0      0.0                          buckets[name] = lst
    45       411   16540000.0  40243.3      0.4                          appends[name] = lst.append
    46                                           
    47       824     737000.0    894.4      0.0                  for name, vals in buckets.items():
    48       822     472000.0    574.2      0.0                      if not vals:
    49                                                                   continue
    50       822   57026000.0  69374.7      1.3                      chunk_stats = from_values(vals)
    51       822    3798000.0   4620.4      0.1                      vals.clear()
    52       822     784000.0    953.8      0.0                      existing = stations.get(name)
    53       822     434000.0    528.0      0.0                      if existing is None:
    54       411     407000.0    990.3      0.0                          stations[name] = chunk_stats
    55                                                               else:
    56       411    1612000.0   3922.1      0.0                          existing.merge(chunk_stats)
    57                                               except OSError:
    58                                                   sys.exit(1)
    59                                           
    60         1    2565000.0 2.56e+06      0.1      output = [f"{key.decode('utf-8')};{stations[key]}\n" for key in sorted(stations)]
    61         1      45000.0  45000.0      0.0      sys.stdout.write("".join(output))
```

| Версия | Что изменил | 10m | 100m |
| :--- | :--- | :---: | :---: |
| v0 | базовый вариант с классом StationStats | 6.14 с | 58.72 с |
| v1 | `__slots__`, `stations.get`, буфер 4 МБ, `stdout.write` | 6.02 с | 58.64 с |
| v2 | словарь температур `temp_map` вместо `float()` | 5.98 с | 60.76 с |
| v3 | чтение чанками по 8 МБ, `from_values` (`min`/`max`/`sum`/`len`) + `merge()` | 5.89 с | 54.83 с |

Время замерял командой `time uv run python versions/v3/main.py data/measurements_100m.txt > /dev/null` (и аналогично для остальных версий и 10m). В v1 и v2 время на 100m почти не изменилось (v2 на 100m даже чуть просела, потому что `float()` на C и так быстрый, а поиск по словарю дает свои накладные расходы, и `update()` все равно вызывается 100 млн раз). Лучший прирост дала v3 (58.72 -> 54.83 с на 100m): вместо вызова `update()` на каждой строке значения собираются по чанкам и считаются встроенными `min`/`max`/`sum`/`len` с объединением через `merge()`.

