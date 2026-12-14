// The tab keeps the current document and results in memory until reset.
const $ = id => document.getElementById(id)
const tools = document.querySelectorAll("nav button")
const actions = {notes: "Generate notes", ask: "Ask question", cards: "Create flashcards", practice: "Create questions"}
let parts = [], mode = "notes", answers = {}, stop = false, busy = false

async function request(path, body) {
  const options = body ? {method: "POST", headers: {"X-Folio": "1"}, body} : {}
  const response = await fetch(path, options)
  const data = await response.json()
  if (!response.ok) throw Error(data.error)
  return data
}

function show(id, text, error = false) {
  $(id).textContent = text
  $(id).classList.toggle("error", error)
}

async function check() {
  try {
    const info = await request("/api/status")
    $("dot").classList.toggle("ready", info.ready)
    show("status", info.ready ? "Ollama ready" : "Set up Ollama")
    show("model", (info.local ? "Local model · " : "Remote server · ") + info.model)
    show("detail", info.detail, !info.ready)
    show("pull", "ollama pull " + info.model)
    show("privacy", info.local ? "Local mode · Excerpts go to Ollama on this computer."
                               : "Remote mode · Excerpts go to the configured model server.")
  } catch {
    show("status", "Server offline")
    show("detail", "Start the Python app and reload this page.", true)
  }
}
$("connection").onclick = () => $("setup").showModal()
$("close").onclick = () => $("setup").close()
$("retry").onclick = check
check()

function setBusy(value) {
  busy = value
  for (const element of document.querySelectorAll("nav button, form input, select, #run, #clear, #choose, #sample")) {
    element.disabled = value
  }
}

async function readPDF(file, name) {
  if (!file || busy) return
  if (file.size > 10 * 1024 * 1024) return show("uploadMessage", "Choose a PDF under 10 MB.", true)
  setBusy(true)
  show("uploadMessage", "Reading PDF…")
  try {
    const data = await request("/api/read", file)
    parts = data.parts
    show("filename", name)
    show("stats", data.pages + (data.pages === 1 ? " page" : " pages") +
      " · " + parts.length + (parts.length === 1 ? " section" : " sections") +
      (data.empty ? " · Skipped pages without text: " + data.empty : ""))
    show("text", parts.join("\n\n"))
    $("part").replaceChildren(new Option("All sections", "all"))
    parts.forEach((_, i) => $("part").add(new Option("Section " + (i + 1), i)))
    $("start").hidden = true
    $("workspace").hidden = $("desk").hidden = false
    chooseMode(mode)
  } catch (error) {
    show("uploadMessage", error.message, true)
  } finally {
    setBusy(false)
    $("file").value = ""
  }
}
$("choose").onclick = () => $("file").click()
$("file").onchange = () => {
  const file = $("file").files[0]
  if (file) readPDF(file, file.name)
}
$("sample").onclick = async () => {
  try {
    const response = await fetch("/sample.pdf")
    if (!response.ok) throw Error("Sample unavailable.")
    await readPDF(await response.blob(), "Binary search.pdf")
  } catch (error) {
    show("uploadMessage", error.message, true)
  }
}
$("drop").ondragover = event => {
  event.preventDefault()
  $("drop").classList.add("over")
}
$("drop").ondragleave = () => $("drop").classList.remove("over")
$("drop").ondrop = event => {
  event.preventDefault()
  $("drop").classList.remove("over")
  const file = event.dataTransfer.files[0]
  if (file) readPDF(file, file.name)
}
$("clear").onclick = () => location.reload()

function chooseMode(name) {
  mode = name
  for (const button of tools) button.setAttribute("aria-pressed", button.dataset.mode === mode)
  if (!parts.length) {
    show("uploadMessage", "Choose a PDF or try the sample to use this tool.")
    $("file").click()
    return
  }
  $("question").hidden = mode !== "ask"
  $("question").required = mode === "ask"
  $("scope").hidden = mode === "ask" || parts.length === 1
  $("run").textContent = actions[mode]
  show("message", mode === "ask" ? "Searches the PDF by keyword. Use terms from the text."
    : "Check generated material against the original PDF.")
  render()
}
for (const button of tools) button.onclick = () => chooseMode(button.dataset.mode)

// Always use textContent, including for user text and model output.
function add(parent, tag, content, className = "") {
  const element = document.createElement(tag)
  element.className = className
  element.dir = "auto"
  element.textContent = content
  parent.append(element)
  return element
}

function render() {
  $("results").replaceChildren()
  const history = answers[mode] || []
  $("save").hidden = !history.length
  for (const item of history) {
    const article = add($("results"), "article", "")
    add(article, "h3", item.title)
    if (Array.isArray(item.result)) {
      item.result.forEach((pair, i) => {
        const title = (i + 1) + ". " + pair.question
        if (mode === "practice") {
          add(article, "p", title)
          const draft = add(article, "textarea", "")
          draft.placeholder = "Try writing your answer first…"
          draft.setAttribute("aria-label", title)
          draft.value = pair.draft || ""
          draft.oninput = () => pair.draft = draft.value
        }
        const box = add(article, "details", "")
        add(box, "summary", mode === "practice" ? "Show worked answer" : title)
        add(box, "div", pair.answer, "answer")
      })
    } else add(article, "p", item.result)
    const source = add(article, "details", "", "source")
    add(source, "summary", "Check source excerpts")
    add(source, "div", item.source)
  }
}

$("stop").onclick = () => {
  stop = true
  show("message", "Stopping after this section…")
}
document.querySelector("form").onsubmit = async event => {
  event.preventDefault()
  if (busy) return
  const question = $("question").value.trim()
  const asking = mode === "ask"
  const selected = $("part").value
  const indices = asking ? [0] : selected === "all" ? parts.map((_, i) => i) : [Number(selected)]
  setBusy(true)
  stop = false
  $("stop").hidden = indices.length < 2
  try {
    for (const [index, i] of indices.entries()) {
      show("message", asking ? "Looking for an answer…" : "Working on section " + (i + 1) + "…")
      const data = await request("/api/study", JSON.stringify({
        task: mode, parts: asking ? parts : [parts[i]], question: asking ? question : ""
      }))
      if (asking) {
        answers.ask ??= []
        answers.ask.unshift({...data, title: question})
        $("question").value = ""
      } else {
        if (index === 0) answers[mode] = []
        answers[mode].push({...data, title: "Section " + (i + 1)})
      }
      render()
      if (stop) break
    }
    show("message", stop ? "Stopped. Completed sections are shown below." :
      mode === "cards" ? "Select a question to reveal its answer." : "Check the answer against the source excerpts.")
  } catch (error) {
    show("message", error.message, true)
    check()
  } finally {
    setBusy(false)
    $("stop").hidden = true
  }
}

$("save").onclick = () => {
  const text = answers[mode].map(({title, result}) => {
    const body = Array.isArray(result)
      ? result.map(pair => pair.question + "\n" + pair.answer).join("\n\n") : result
    return title + "\n\n" + body
  }).join("\n\n")
  const link = document.createElement("a")
  link.href = URL.createObjectURL(new Blob([text], {type: "text/plain;charset=utf-8"}))
  link.download = "folio-" + mode + ".txt"
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 1000)
}
