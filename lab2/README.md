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

| Версия | Что изменил | 10m | 100m |
| :--- | :--- | :---: | :---: |
| v0 | базовый вариант с классом StationStats | 6.14 с | 58.72 с |
