-- Pandoc Lua filter used by `make pdf` to typeset spec/quic-decoder-spec.md through LaTeX.
--
-- It maps GitHub's math syntax onto pandoc's, and keeps wide tables, long code spans and code
-- blocks inside the page. It changes only the layout, never the text.

local stringify = pandoc.utils.stringify

-- The spec's first paragraph, "Draft <n>, <date>.", becomes the date under the title.
local function draft_line_as_date(doc)
  local first = doc.blocks[1]
  if first and first.t == 'Para' and stringify(first):match('^Draft ') then
    doc.meta.date = pandoc.MetaInlines(first.content)
    doc.blocks:remove(1)
  end
  -- "**Editor.** Name. ..." also names the author of the title page: "Name, editor".
  local second = doc.blocks[1]
  if second and second.t == 'Para' and second.content[1] and second.content[1].t == 'Strong'
      and stringify(second.content[1]) == 'Editor.' then
    local name = stringify(second):match('^Editor%.%s+([^.]+)%.')
    if name then
      doc.meta.author = pandoc.MetaInlines({ pandoc.Str(name .. ', editor') })
    end
  end
  return doc
end

-- GitHub writes inline math as $...$ or as $`...`$. Pandoc's gfm reader reads the second form as
-- math whose text starts and ends with a backtick: drop the backticks.
local function Math(m)
  local inner = m.text:match('^`(.*)`$')
  if inner then
    m.text = inner
    return m
  end
end

-- GitHub writes display math as a fenced block of class `math`. Other code blocks are set one
-- size smaller, so that lines of up to about 100 characters fit.
local function CodeBlock(cb)
  if cb.classes:includes('math') then
    return pandoc.Para({ pandoc.Math('DisplayMath', cb.text) })
  end
  if FORMAT:match('latex') then
    return {
      pandoc.RawBlock('latex', '\\begingroup\\small'),
      cb,
      pandoc.RawBlock('latex', '\\endgroup'),
    }
  end
end

-- Long code spans without spaces (SHA-256 values, paths, URLs) may break after any character, at
-- a small cost, so that LaTeX breaks them only where a line or a table cell needs it.
local tex_special = {
  ['\\'] = '\\textbackslash{}', ['{'] = '\\{', ['}'] = '\\}', ['$'] = '\\$', ['&'] = '\\&',
  ['#'] = '\\#', ['%'] = '\\%', ['_'] = '\\_', ['~'] = '\\textasciitilde{}',
  ['^'] = '\\textasciicircum{}',
}

local function Code(c)
  if not FORMAT:match('latex') or utf8.len(c.text) < 16 or c.text:find('%s') then
    return nil
  end
  local parts = {}
  for _, cp in utf8.codes(c.text) do
    local ch = utf8.char(cp)
    parts[#parts + 1] = (tex_special[ch] or ch) .. '\\penalty100{}'
  end
  return pandoc.RawInline('latex', '\\texttt{' .. table.concat(parts) .. '}')
end

-- GitHub tables have no column widths, so LaTeX would set every column on one line. A table whose
-- widest cells add up to more than a line gets relative widths, from each column's widest cell.
-- Code counts 1.2 times, since the monospaced font is wider than the text font.
local LINE_CHARS = 85

local function cell_length(contents)
  local n = utf8.len(stringify(contents)) or 0
  contents:walk({ Code = function(c) n = n + 0.2 * (utf8.len(c.text) or 0) end })
  return n
end

local function Table(t)
  local ncols = #t.colspecs
  local widest = {}
  for i = 1, ncols do widest[i] = 0 end
  local function scan(rows)
    for _, row in ipairs(rows) do
      local col = 1
      for _, cell in ipairs(row.cells) do
        local span = cell.col_span or 1
        if span == 1 and col <= ncols then
          widest[col] = math.max(widest[col], cell_length(cell.contents))
        end
        col = col + span
      end
    end
  end
  scan(t.head.rows)
  for _, body in ipairs(t.bodies) do scan(body.body) end

  local total = 0
  for i = 1, ncols do total = total + widest[i] end
  if total <= LINE_CHARS then return nil end

  local weight, sum = {}, 0
  for i = 1, ncols do
    weight[i] = math.max(math.min(widest[i], 70), 12)
    sum = sum + weight[i]
  end
  for i = 1, ncols do
    t.colspecs[i] = { t.colspecs[i][1], weight[i] / sum }
  end
  return t
end

-- Numbers written with spaces between digit groups ("2 144 600") stay on one line.
local function Inlines(inlines)
  for i = #inlines - 2, 1, -1 do
    local x, sp, y = inlines[i], inlines[i + 1], inlines[i + 2]
    if x.t == 'Str' and sp.t == 'Space' and y.t == 'Str'
        and x.text:match('%f[%d]%d%d?%d$') and y.text:match('^%d%d%d%f[^%d]') then
      inlines[i] = pandoc.Str(x.text .. '\u{00A0}' .. y.text)
      inlines:remove(i + 2)
      inlines:remove(i + 1)
    end
  end
  return inlines
end

-- Tables are measured before long code spans turn into raw LaTeX, which has no length to measure.
return {
  { Pandoc = draft_line_as_date },
  { Inlines = Inlines, Math = Math, CodeBlock = CodeBlock, Table = Table },
  { Code = Code },
}
