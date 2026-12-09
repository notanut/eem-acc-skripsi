-- Pandoc filter for tools/build_ieee_full.py: renders tables, figures and code blocks as IEEEtran floats.
-- Tables with four or more columns and figures marked {.wide} span both columns (table*, figure*); code blocks
-- (the algorithms) become full-width figures in small verbatim.

local function latex(blocks)
  return pandoc.write(pandoc.Pandoc(blocks), "latex")
end

local function inl(inlines)
  return latex({ pandoc.Plain(inlines) })
end

local function cell_text(cell)
  local s = latex(cell.contents):gsub("\n+$", ""):gsub("\n", " ")
  return s
end

function Table(tbl)
  local function plain_len(row)
    local n = 0
    for _, c in ipairs(row.cells) do n = n + #pandoc.utils.stringify(c.contents) + 2 end
    return n
  end
  local longest = 0
  for _, row in ipairs(tbl.head.rows) do longest = math.max(longest, plain_len(row)) end
  for _, body in ipairs(tbl.bodies) do
    for _, row in ipairs(body.body) do longest = math.max(longest, plain_len(row)) end
  end
  local wide = longest > 62
  local aligns = {}
  for _, spec in ipairs(tbl.colspecs) do
    local a = spec[1]
    if a == "AlignRight" then table.insert(aligns, "r")
    elseif a == "AlignCenter" then table.insert(aligns, "c")
    else table.insert(aligns, "l") end
  end
  local env = wide and "table*" or "table"
  local width = wide and "\\textwidth" or "\\columnwidth"
  local rows = {}
  local function add_rows(rs)
    for _, row in ipairs(rs) do
      local cells = {}
      for _, c in ipairs(row.cells) do table.insert(cells, cell_text(c)) end
      table.insert(rows, table.concat(cells, " & ") .. " \\\\")
    end
  end
  local head = {}
  for _, row in ipairs(tbl.head.rows) do
    local cells = {}
    for _, c in ipairs(row.cells) do table.insert(cells, cell_text(c)) end
    table.insert(head, table.concat(cells, " & ") .. " \\\\")
  end
  for _, body in ipairs(tbl.bodies) do add_rows(body.body) end
  local cap = ""
  if tbl.caption and tbl.caption.long and #tbl.caption.long > 0 then
    cap = latex(tbl.caption.long):gsub("\n+$", "")
  end
  local out = {
    "\\begin{" .. env .. "}[!t]",
    cap ~= "" and ("\\caption{" .. cap .. "}") or "",
    "\\centering\\footnotesize",
    "\\begin{adjustbox}{max width=" .. width .. "}",
    "\\begin{tabular}{@{}" .. table.concat(aligns) .. "@{}}",
    "\\toprule",
    table.concat(head, "\n"),
    "\\midrule",
    table.concat(rows, "\n"),
    "\\bottomrule",
    "\\end{tabular}",
    "\\end{adjustbox}",
    "\\end{" .. env .. "}",
  }
  return pandoc.RawBlock("latex", table.concat(out, "\n"))
end

function Figure(fig)
  local img
  pandoc.walk_block(fig, { Image = function(i) img = i end })
  if not img then return nil end
  local wide = img.classes:includes("wide")
  local env = wide and "figure*" or "figure"
  local width = wide and "0.85\\textwidth" or "\\columnwidth"
  local cap = ""
  if fig.caption and fig.caption.long and #fig.caption.long > 0 then
    cap = latex(fig.caption.long):gsub("\n+$", "")
  end
  return pandoc.RawBlock("latex", table.concat({
    "\\begin{" .. env .. "}[!t]",
    "\\centering",
    "\\includegraphics[width=" .. width .. "]{" .. img.src .. "}",
    "\\caption{" .. cap .. "}",
    "\\end{" .. env .. "}",
  }, "\n"))
end

function CodeBlock(cb)
  local title = cb.attributes["title"] or ""
  return pandoc.RawBlock("latex", table.concat({
    "\\begin{figure*}[!t]",
    "\\footnotesize\\textbf{" .. title .. "}\\par\\vspace{2pt}\\hrule\\vspace{2pt}",
    "\\scriptsize",
    "\\begin{verbatim}",
    cb.text,
    "\\end{verbatim}",
    "\\end{figure*}",
  }, "\n"))
end
