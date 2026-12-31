/* Optional language suggestion for the home page. Never redirects. */
(function () {
  var dataEl = document.getElementById("lang-suggest-data");
  var box = document.querySelector(".lang-suggest");
  if (!dataEl || !box) return;
  var data;
  try { data = JSON.parse(dataEl.textContent); } catch (e) { return; }
  var storeKey = "prc-home-lang-suggest";
  try { if (localStorage.getItem(storeKey) === "dismissed") return; } catch (e) {}

  function byCode(code) {
    for (var i = 0; i < data.languages.length; i++) {
      if (data.languages[i].code === code) return data.languages[i];
    }
    return null;
  }

  function matchTag(tag) {
    tag = String(tag || "").toLowerCase().replace(/_/g, "-");
    if (!tag) return null;
    if (tag === "es-419" || tag.indexOf("es-419-") === 0 || /^es-(mx|us|419|ar|cl|co|pe|ve|ec|gt|cu|bo|do|hn|py|sv|ni|cr|pa|uy|pr)\b/.test(tag)) {
      return byCode("es-419") || byCode("es");
    }
    if (tag === "pt-br" || tag.indexOf("pt-br") === 0) return byCode("pt-br") || byCode("pt-pt");
    if (tag === "pt-pt" || tag === "pt" || tag.indexOf("pt-") === 0) return byCode("pt-pt") || byCode("pt-br");
    if (tag === "zh-hant" || tag.indexOf("zh-hant") === 0 || /^zh-(tw|hk|mo)\b/.test(tag)) return byCode("zh-hant") || byCode("zh-hans");
    if (tag === "zh-hans" || tag.indexOf("zh-hans") === 0 || tag === "zh" || /^zh-(cn|sg)\b/.test(tag)) return byCode("zh-hans") || byCode("zh-hant");
    if (tag === "nb" || tag === "no" || tag.indexOf("nb-") === 0 || tag.indexOf("no-") === 0) return byCode("nb");
    for (var i = 0; i < data.languages.length; i++) {
      var lang = data.languages[i];
      var code = lang.code.toLowerCase();
      var html = lang.htmlLang.toLowerCase();
      if (tag === code || tag === html || tag.indexOf(code + "-") === 0 || tag.indexOf(html.toLowerCase() + "-") === 0) return lang;
    }
    var base = tag.split("-")[0];
    return byCode(base);
  }

  var offered = (navigator.languages && navigator.languages.length) ? navigator.languages : [navigator.language || ""];
  var match = null;
  for (var i = 0; i < offered.length && !match; i++) match = matchTag(offered[i]);
  if (!match || match.code === data.current) return;

  var shown = match.code === "en" && data.englishName ? data.englishName : match.name;
  var message = data.message.replace("{language}", shown);
  var action = data.action.replace("{language}", shown);
  box.hidden = false;
  box.innerHTML = "";
  var text = document.createElement("p");
  text.textContent = message;
  var link = document.createElement("a");
  link.href = match.href;
  link.hreflang = match.htmlLang;
  link.lang = match.htmlLang;
  link.textContent = action;
  var button = document.createElement("button");
  button.type = "button";
  button.textContent = data.dismiss;
  button.addEventListener("click", function () {
    box.hidden = true;
    try { localStorage.setItem(storeKey, "dismissed"); } catch (e) {}
  });
  box.appendChild(text);
  box.appendChild(link);
  box.appendChild(button);
})();
