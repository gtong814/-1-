# 移除 fig.show()，改為直接輸出至 public/index.html 供 GitHub Pages 讀取
output_file = "public/index.html"
fig.write_html(output_file, include_plotlyjs="cdn", full_html=True)
print(f"已成功匯出互動式網頁：{output_file}")
