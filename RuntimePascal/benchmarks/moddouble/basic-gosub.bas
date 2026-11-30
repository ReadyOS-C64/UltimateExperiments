10 x%=12345:m%=16381
20 for i=1 to 5000
30 gosub 100
40 next i
50 print x%:end
100 x%=x%+x%
110 if x%>=m% then x%=x%-m%
120 return
