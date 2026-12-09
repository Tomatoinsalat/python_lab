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
File: /Users/user/Documents/python_lab/lab2/src/lab2/main.py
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
```

| Версия | Что изменил | 10m | 100m |
| :--- | :--- | :---: | :---: |
| v0 | базовый вариант с классом StationStats | 6.14 с | 58.72 с |
| v1 | `__slots__`, `stations.get`, буфер 4 МБ, `stdout.write` | 6.02 с | 58.64 с |
