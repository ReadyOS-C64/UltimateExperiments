10 x%=12345:m%=16381
20 for i=1 to 5000
30 x%=x%+x%
40 if x%>=m% then x%=x%-m%
50 next i
60 print x%:end
