"use strict";
/**
 * 图面规范检查 - 立创EDA专业版扩展
 *
 * 检查项：
 *   1. 器件本体互相重叠          SYM-SYM   器件本体框相交
 *   2. 文字压器件符号            TXT-SYM   位号/型号/网络名文字框与器件本体相交
 *   3. 网络名称互相重叠          LBL-LBL   两个网络名文字框相交
 *   4. 游离导线                  WIRE-DANGLE 导线端点在空处，没接到任何引脚/导线/标签
 *
 * 几何来源（全部是"画出来的东西"，不做反推）：
 *   - 器件本体：SCH_SourcePin.getGeometry() 的 bodyBBox（官方权威，含旋转镜像，不含引脚伸出部分）
 *   - 文字框：getExportDocumentFile(...,'SVG') 导出的矢量图中每个 <text> 的
 *             x / y / font-size / text-anchor / rotate
 *   - 导线：sch_PrimitiveWire.line
 *
 * 全程只读：不修改任何图元、网表或工程数据。
 *
 * 入口契约与内建扩展一致：本文件求值后暴露 edaEsbuildExportName，
 * 其返回对象的方法名对应 extension.json 中 headerMenus[].registerFn。
 */

var edaEsbuildExportName = (function () {
  // Reported by lint()/describe() so a caller can tell whether the RUNNING module
  // is the one that was just installed. EasyEDA does not hot-reload extension JS.
  var EXT_VERSION = "5.3.0";
  // One colour per rule. A glance at the canvas then tells you WHICH rule fired,
  // not merely that something is wrong.
  var MARK_COLORS = {
    "SYM-SYM": { r: 220, g: 32, b: 32, alpha: 255 },     // red    - blockers
    "SYM-WIRE": { r: 235, g: 90, b: 20, alpha: 255 },     // orange-red
    "TXT-SYM": { r: 150, g: 60, b: 200, alpha: 255 },     // purple
    "TXT-NET": { r: 200, g: 40, b: 160, alpha: 255 },     // magenta
    "LBL-LBL": { r: 40, g: 90, b: 220, alpha: 255 },      // blue
    "TXT-TXT": { r: 40, g: 150, b: 200, alpha: 255 },     // cyan-blue
    "WIRE-DANGLE": { r: 240, g: 140, b: 0, alpha: 255 },  // amber
    "LBL-SYM": { r: 120, g: 20, b: 160, alpha: 255 },     // deep purple
    "LBL-PIN": { r: 160, g: 70, b: 0, alpha: 255 },       // brown
    "ATTR-PIN": { r: 180, g: 150, b: 0, alpha: 255 },     // dark yellow
    "LBL-GND": { r: 0, g: 140, b: 120, alpha: 255 },      // teal
    "LBL-ATTR": { r: 140, g: 60, b: 140, alpha: 255 },    // plum
    "LBL-NET": { r: 0, g: 100, b: 200, alpha: 255 },      // blue
    "LBL-NETSYM": { r: 190, g: 0, b: 60, alpha: 255 },    // crimson
    "FLAG-WIRE": { r: 220, g: 110, b: 0, alpha: 255 },    // orange
    "WIRE-PIN-STUB": { r: 150, g: 0, b: 0, alpha: 255 },  // dark red
    "NET-NAME-OVER-NET": { r: 0, g: 90, b: 90, alpha: 255 }, // dark teal
  };

  var PIN_TOL = 1.5;        // wire endpoint this close to a pin counts as connected
  var WIRE_TOL = 1.5;       // endpoint this close to another wire counts as connected
  var SHRINK = 0.5;         // ignore hairline touching when comparing boxes
  // Silkscreen-over-wire is off: text extents are estimated (chars x font-size x
  // CHAR_W), and at this precision it fires on pin names drawn beside the body.
  // Flip to true once text boxes come from real metrics.
  var ENABLE_TEXT_WIRE = false;
  // A symbol this small has no room for value text inside it. IC symbols are
  // bigger than this and legitimately carry their part number inside.
  var SMALL_PART_AREA = 1200;
  // Auto-fix ladder. Moving is preferred; shrinking is only allowed above the
  // absolute floor, because unreadable labels are not a fix.
  var FIX_FONT_SCALES = [0.85, 0.75, 0.65];
  var FIX_FONT_FLOOR = 5;
  var ASC = 0.72;           // cap height above the baseline
  var DESC = 0.02;          // ideographic baseline: glyphs do not hang below it

  /**
   * Per-character advance widths for Arial/Helvetica, in 1/1000 em (the public
   * AFM values). Arial is metrically compatible with Helvetica, so these are the
   * real advances the renderer uses — no more "chars x average width" guesses,
   * which were the single largest source of text-box error.
   */
  var ARIAL_W = {
    " ": 278, "!": 278, '"': 355, "#": 556, "$": 556, "%": 889, "&": 667,
    "'": 191, "(": 333, ")": 333, "*": 389, "+": 584, ",": 278, "-": 333,
    ".": 278, "/": 278, ":": 278, ";": 278, "<": 584, "=": 584, ">": 584,
    "?": 556, "@": 1015, "[": 278, "\\": 278, "]": 278, "^": 469, "_": 556,
    "`": 333, "{": 334, "|": 260, "}": 334, "~": 584,
    "0": 556, "1": 556, "2": 556, "3": 556, "4": 556, "5": 556, "6": 556,
    "7": 556, "8": 556, "9": 556,
    "A": 667, "B": 667, "C": 722, "D": 722, "E": 667, "F": 611, "G": 778,
    "H": 722, "I": 278, "J": 500, "K": 667, "L": 556, "M": 833, "N": 722,
    "O": 778, "P": 667, "Q": 778, "R": 722, "S": 667, "T": 611, "U": 722,
    "V": 667, "W": 944, "X": 667, "Y": 667, "Z": 611,
    "a": 556, "b": 556, "c": 500, "d": 556, "e": 556, "f": 278, "g": 556,
    "h": 556, "i": 222, "j": 222, "k": 500, "l": 222, "m": 833, "n": 556,
    "o": 556, "p": 556, "q": 556, "r": 333, "s": 500, "t": 278, "u": 556,
    "v": 500, "w": 722, "x": 500, "y": 500, "z": 500
  };
  var FULLWIDTH = 1000;     // CJK and other full-width glyphs

  /** Advance width of a string at a given font size, in drawing units. */
  function textWidth(text, fs) {
    var total = 0;
    for (var i = 0; i < text.length; i++) {
      var ch = text.charAt(i);
      var w = ARIAL_W[ch];
      if (w === undefined) {
        // Anything outside the Latin table is treated as full-width. That covers
        // CJK, which is what shows up in Chinese schematics ("插件电容").
        w = (ch.charCodeAt(0) > 0x2e80) ? FULLWIDTH : 556;
      }
      total += w;
    }
    return (total / 1000) * fs;
  }

  // Text inside these groups belongs to the drawing frame, not the circuit.
  var FRAME_OWNERS = { sheet: 1, table: 1 };
  // Text that may legitimately sit over a symbol (pin numbers/names).
  var PIN_TEXT_OWNERS = { part_pin: 1 };

  // ---------------------------------------------------------------- geometry

  function boxOverlap(a, b, s) {
    var p = s || 0;
    return !(a[2] - p <= b[0] + p || b[2] - p <= a[0] + p ||
             a[3] - p <= b[1] + p || b[3] - p <= a[1] + p);
  }

  function nearPoint(pt, list, tol) {
    for (var i = 0; i < list.length; i++) {
      var dx = pt[0] - list[i][0], dy = pt[1] - list[i][1];
      if (dx * dx + dy * dy <= tol * tol) return true;
    }
    return false;
  }

  /** Overlapping part of two boxes, or null. */
  function intersect(a, b) {
    var r = [Math.max(a[0], b[0]), Math.max(a[1], b[1]),
             Math.min(a[2], b[2]), Math.min(a[3], b[3])];
    return (r[2] > r[0] && r[3] > r[1]) ? r : null;
  }

  /** Grow (positive) or shrink (negative) a box on every side. */
  function shrinkBox(b, d) {
    return [b[0] + d, b[1] + d, b[2] - d, b[3] - d];
  }

  /** Liang-Barsky: does segment a-b pass through rect? */
  function segHitsRect(a, b, r, shrink) {
    var s = shrink || 0;
    var x0 = r[0] + s, y0 = r[1] + s, x1 = r[2] - s, y1 = r[3] - s;
    if (x1 <= x0 || y1 <= y0) return false;
    var dx = b[0] - a[0], dy = b[1] - a[1];
    var t0 = 0, t1 = 1;
    var edges = [[-dx, a[0] - x0], [dx, x1 - a[0]], [-dy, a[1] - y0], [dy, y1 - a[1]]];
    for (var i = 0; i < edges.length; i++) {
      var p = edges[i][0], q = edges[i][1];
      if (p === 0) {
        if (q < 0) return false;
      } else {
        var t = q / p;
        if (p < 0) {
          if (t > t1) return false;
          if (t > t0) t0 = t;
        } else {
          if (t < t0) return false;
          if (t < t1) t1 = t;
        }
      }
    }
    return t0 <= t1;
  }

  function pointOnSegment(p, a, b, tol) {
    var dx = b[0] - a[0], dy = b[1] - a[1];
    var L2 = dx * dx + dy * dy;
    if (L2 === 0) return nearPoint(p, [a], tol);
    var t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2;
    if (t < -0.005 || t > 1.005) return false;
    var px = a[0] + t * dx, py = a[1] + t * dy;
    return (p[0] - px) * (p[0] - px) + (p[1] - py) * (p[1] - py) <= tol * tol;
  }

  // ---------------------------------------------------------------- identity

  async function resolveIdentity(info, sampleIds) {
    var candidates = [];
    var data = info.data || [];
    for (var i = 0; i < data.length; i++) {
      var b = data[i];
      if (b.itemType !== "Board" || !b.schematic) continue;
      var pages = b.schematic.page || [];
      for (var j = 0; j < pages.length; j++) {
        candidates.push({
          projectId: info.uuid,
          schematicName: b.schematic.name,
          pageName: pages[j].name,
        });
      }
    }
    for (var c = 0; c < candidates.length; c++) {
      for (var k = 0; k < sampleIds.length; k++) {
        try {
          var r = await eda.sch_SourcePin.getGeometry(
            Object.assign({}, candidates[c], { primitiveId: sampleIds[k] }));
          if (r && r.ok && Array.isArray(r.value) && r.value.length > 0) return candidates[c];
        } catch (e) { /* next */ }
      }
    }
    return null;
  }

  // ---------------------------------------------------------------- collect

  async function collectBodies() {
    var info = await eda.dmt_Project.getCurrentProjectInfo();
    if (!info) throw new Error("没有打开的工程");

    var comps = (await eda.sch_PrimitiveComponent.getAll()) || [];
    var parts = [];
    for (var i = 0; i < comps.length; i++) {
      if (comps[i].componentType === "part" && comps[i].designator) parts.push(comps[i]);
    }
    if (!parts.length) throw new Error("当前图页没有器件");

    var sampleIds = parts.slice(0, 3).map(function (p) { return p.primitiveId; });
    var identity = await resolveIdentity(info, sampleIds);
    if (!identity) throw new Error("无法定位当前图页身份（projectId/schematicName/pageName）。请确认工程已加载完再试。");

    var bodies = [];
    var noBody = [];
    var allPins = [];
    var allStubs = [];
    var allParts = [];

    // Net ports, ground symbols and other non-part primitives terminate wires
    // too. Without their positions every wire attached to one looked dangling.
    var hasGndSymbol = false;
    for (var oi = 0; oi < comps.length; oi++) {
      var oc = comps[oi];
      if (oc.componentType === "part") continue;
      if (typeof oc.x === "number" && typeof oc.y === "number") allPins.push([oc.x, oc.y]);
      if (String(oc.net || "").toUpperCase() === "GND") hasGndSymbol = true;
    }

    for (var n = 0; n < parts.length; n++) {
      var p = parts[n];
      var pins = [];
      var body = null;
      try {
        var r = await eda.sch_SourcePin.getGeometry(
          Object.assign({}, identity, { primitiveId: p.primitiveId }));
        if (r && r.ok && Array.isArray(r.value)) {
          for (var q = 0; q < r.value.length; q++) {
            var pin = r.value[q];
            pins.push([pin.x, pin.y]);
            if (!body && pin.bodyBBox) {
              body = [pin.bodyBBox.minX, pin.bodyBBox.minY, pin.bodyBBox.maxX, pin.bodyBBox.maxY];
            }
          }
        }
      } catch (e) { /* no body */ }

      // Pin POSITIONS must come from the primitive API, not from the source
      // geometry API. They disagree on rotated parts: for a 180°-rotated header
      // the source layer reported x=712 while the wires actually terminate at
      // x=739 — 27 units apart. Using the wrong set makes every wire attached to
      // such a part look dangling.
      var primPins = [];
      var primStubs = [];
      try {
        var prim = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(p.primitiveId)) || [];
        for (var pq = 0; pq < prim.length; pq++) {
          if (typeof prim[pq].x !== "number" || typeof prim[pq].y !== "number") continue;
          primPins.push([prim[pq].x, prim[pq].y]);
          // Record the pin's drawn stub: connection point -> body-side end.
          // A wire may legitimately start at the body edge and cover the stub
          // (measured: U1 pin 5 connects at (-120,105) with length 10, and a wire
          // endpoint sat exactly at (-110,105), the body-side end). Testing only
          // the connection point reports such a wire as dangling.
          var rad = ((prim[pq].rotation || 0) * Math.PI) / 180;
          var len = Number(prim[pq].pinLength) || 0;
          if (len > 0) {
            primStubs.push([
              [prim[pq].x, prim[pq].y],
              [prim[pq].x - Math.cos(rad) * len, prim[pq].y - Math.sin(rad) * len],
            ]);
          }
        }
      } catch (e2) { /* keep the source-derived pins */ }
      if (primPins.length) pins = primPins;
      for (var ps = 0; ps < primStubs.length; ps++) allStubs.push(primStubs[ps]);

      // Pins are collected even when the body is unknown: a multi-part symbol
      // with no bodyBBox still terminates wires, and dropping its pins made
      // every wire attached to it look dangling.
      for (var pi = 0; pi < pins.length; pi++) allPins.push(pins[pi]);

      if (body) bodies.push({ ref: p.designator, rect: body, pins: pins });
      else noBody.push(p.designator);
    }
    for (var ap = 0; ap < parts.length; ap++) {
      allParts.push({ ref: parts[ap].designator, x: parts[ap].x, y: parts[ap].y });
    }
    return { bodies: bodies, noBody: noBody, allPins: allPins,
             allStubs: allStubs, allParts: allParts, hasGndSymbol: hasGndSymbol };
  }

  async function collectWires() {
    var raw = (await eda.sch_PrimitiveWire.getAll()) || [];
    var segs = [];
    for (var i = 0; i < raw.length; i++) {
      var line = raw[i].line || [];
      for (var k = 0; k + 3 < line.length; k += 2) {
        var a = [line[k], line[k + 1]];
        var b = [line[k + 2], line[k + 3]];
        if (Math.abs(a[0] - b[0]) < 1e-9 && Math.abs(a[1] - b[1]) < 1e-9) continue;
        segs.push({ a: a, b: b, net: raw[i].net || "" });
      }
    }
    return segs;
  }

  /** Net-label attach points, from attributes not owned by a component. */
  async function collectLabelAnchors() {
    var attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
    var comps = (await eda.sch_PrimitiveComponent.getAll()) || [];
    var byId = {};
    for (var i = 0; i < comps.length; i++) byId[comps[i].primitiveId] = 1;
    var out = [];
    for (var j = 0; j < attrs.length; j++) {
      var a = attrs[j];
      if (a.key !== "Name" || !a.value) continue;
      if (a.parentPrimitiveId && byId[a.parentPrimitiveId]) continue;
      out.push([a.x, a.y]);
    }
    return out;
  }

  // ---------------------------------------------------------------- SVG text

  /** Parse every <text> of the exported SVG with the group that owns it. */
  function parseSvgTexts(svg) {
    var out = [];
    var tagRe = /<(\/?)(g|text)\b([^>]*)>/g;
    var stack = [];
    var m;
    while ((m = tagRe.exec(svg))) {
      var closing = m[1] === "/";
      var name = m[2];
      var attrsStr = m[3];

      if (name === "g") {
        if (closing) { if (stack.length) stack.pop(); continue; }
        var pm = /c_partid="([^"]*)"/.exec(attrsStr);
        stack.push(pm ? pm[1] : undefined);
        if (/\/\s*$/.test(attrsStr) && stack.length) stack.pop();
        continue;
      }
      if (closing) continue;

      var end = svg.indexOf("</text>", tagRe.lastIndex);
      if (end < 0) break;
      var body = svg.slice(tagRe.lastIndex, end);
      var tsp = /<tspan[^>]*>([\s\S]*?)<\/tspan>/.exec(body);
      var text = (tsp ? tsp[1] : body).replace(/<[^>]+>/g, "").trim();

      if (text) {
        var attr = function (nm) {
          var mm = new RegExp("\\b" + nm + '="([^"]*)"').exec(attrsStr);
          return mm ? mm[1] : null;
        };
        var fsMatch = /font-size:\s*([\d.]+)/.exec(attrsStr);
        var rot = /rotate\(\s*(-?[\d.]+)/.exec(attr("transform") || "");
        // EasyEDA writes c_partid on the <text> element itself, but a pin name
        // nests inside <g c_partid="part_pin"> while still carrying
        // c_partid="part_attr". The element attribute alone therefore cannot tell
        // a pin name from a designator; the enclosing group can.
        var owner = attr("c_partid");
        var inPinGroup = false;
        var inPartGroup = false;
        var inNetGroup = false;
        for (var s3 = 0; s3 < stack.length; s3++) {
          if (stack[s3] === "part_pin") inPinGroup = true;
          else if (stack[s3] === "part") inPartGroup = true;
          else if (stack[s3] === "netport" || stack[s3] === "netflag") inNetGroup = true;
        }
        if (!owner) {
          for (var s2 = stack.length - 1; s2 >= 0; s2--) {
            if (stack[s2]) { owner = stack[s2]; break; }
          }
        }
        out.push({
          svgId: attr("id"),
          text: text,
          x: Number(attr("x") || 0),
          y: Number(attr("y") || 0),
          fs: fsMatch ? Number(fsMatch[1]) : 7,
          anchor: attr("text-anchor") || "start",
          angle: rot ? Number(rot[1]) : 0,
          owner: owner,
          inPinGroup: inPinGroup,
          inPartGroup: inPartGroup,
          inNetGroup: inNetGroup,
        });
      }
      tagRe.lastIndex = end + 7;
    }
    return out;
  }

  /** Axis-aligned EDA box for one drawn text element. */
  function textBox(t) {
    var w = textWidth(t.text, t.fs);
    var asc = t.fs * ASC;
    var desc = t.fs * DESC;
    var left = t.anchor === "middle" ? t.x - w / 2 : t.anchor === "end" ? t.x - w : t.x;
    var top = t.y - asc;
    var bottom = t.y + desc;

    var corners = [[left, top], [left + w, top], [left + w, bottom], [left, bottom]];
    var rad = (t.angle * Math.PI) / 180;
    var cos = Math.cos(rad), sin = Math.sin(rad);
    var minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    for (var i = 0; i < corners.length; i++) {
      var dx = corners[i][0] - t.x, dy = corners[i][1] - t.y;
      var rx = t.x + cos * dx - sin * dy;
      var ry = t.y + sin * dx + cos * dy;
      if (rx < minX) minX = rx;
      if (rx > maxX) maxX = rx;
      if (ry < minY) minY = ry;
      if (ry > maxY) maxY = ry;
    }
    // SVG y grows downward; EDA y grows upward.
    return [minX, -maxY, maxX, -minY];
  }

  async function collectTexts() {
    var f = await eda.sch_ManufactureData.getExportDocumentFile(
      "figcheck", "SVG", {}, "Current Schematic Page");
    if (!f) return null;
    var svg = await f.text();
    var raw = parseSvgTexts(svg);
    // The exporter can emit the same label twice at identical coordinates (a
    // visible and a hidden copy of a net flag's name). Counting both makes a
    // label "overlap itself" and doubles every wire contact, so dedupe by
    // position + content before anything else looks at them.
    var texts = [];
    var seen = {};
    for (var si = 0; si < raw.length; si++) {
      var key = raw[si].text + "@" + Math.round(raw[si].x * 10) + "," + Math.round(raw[si].y * 10) +
                "," + Math.round((raw[si].angle || 0));
      if (seen[key]) continue;
      seen[key] = 1;
      texts.push(raw[si]);
    }
    for (var i = 0; i < texts.length; i++) texts[i].box = textBox(texts[i]);
    var extra = parsePartsAndWires(svg);
    return { texts: texts, netSyms: parseNetSymbolBoxes(svg),
             partGroups: extra.groups, wires: extra.wires };
  }

  /**
   * Part outlines and wire segments taken from the exported drawing.
   *
   * Used as the fallback body for parts whose bodyBBox is unavailable, and as
   * the only wire source for the "component lying on a wire" check.
   */
  function parsePartsAndWires(svg) {
    var DESIGNATOR = /^[A-Z]{1,3}\d+$/;
    var tagRe = /<(\/?)(g|text|polyline|polygon|path|rect|line)\b([^>]*?)\/?>/g;
    var stack = [], parts = {}, wires = [], pid = 0, m;
    while ((m = tagRe.exec(svg))) {
      var closing = m[1] === "/", tag = m[2], at = m[3];
      if (tag === "g") {
        if (closing) { if (stack.length) stack.pop(); continue; }
        var pm = /c_partid="([^"]*)"/.exec(at);
        var kind = pm ? pm[1] : null;
        var e = { kind: kind, id: null };
        if (kind === "part") { pid += 1; e.id = pid; parts[pid] = { ref: null, pts: [] }; }
        stack.push(e);
        if (/\/\s*$/.test(at) && stack.length) stack.pop();
        continue;
      }
      if (closing) continue;

      if (tag === "text") {
        var end = svg.indexOf("</text>", tagRe.lastIndex);
        var body = end > 0 ? svg.slice(tagRe.lastIndex, end) : "";
        var tsp = /<tspan[^>]*>([\s\S]*?)<\/tspan>/.exec(body);
        var txt = (tsp ? tsp[1] : body).replace(/<[^>]+>/g, "").trim();
        if (txt && DESIGNATOR.test(txt)) {
          for (var s0 = stack.length - 1; s0 >= 0; s0--) {
            if (stack[s0].id) {
              if (!parts[stack[s0].id].ref) parts[stack[s0].id].ref = txt;
              break;
            }
          }
        }
        tagRe.lastIndex = end + 7;
        continue;
      }

      var inPart = null, innermost = null, isWire = false;
      for (var s = stack.length - 1; s >= 0; s--) {
        if (stack[s].id && !inPart) inPart = stack[s].id;
        if (stack[s].kind && !innermost) innermost = stack[s].kind;
      }
      if (innermost === "wire") isWire = true;
      var own = /c_partid="([^"]*)"/.exec(at);
      if (own && own[1] === "wire") isWire = true;

      var num = function (k) { var mm = new RegExp("\\b" + k + '="(-?[\\d.]+)"').exec(at); return mm ? Number(mm[1]) : null; };
      var pts = [];
      if (tag === "polyline" || tag === "polygon") {
        var pmm = /points="([^"]*)"/.exec(at);
        if (pmm) {
          var ns = pmm[1].match(/-?\d+(?:\.\d+)?/g) || [];
          for (var i = 0; i + 1 < ns.length; i += 2) pts.push([Number(ns[i]), Number(ns[i + 1])]);
        }
      } else if (tag === "rect") {
        var x = num("x"), y = num("y"), w = num("width"), h = num("height");
        if (x !== null) pts = [[x, y], [x + w, y], [x + w, y + h], [x, y + h]];
      } else if (tag === "line") {
        pts = [[num("x1"), num("y1")], [num("x2"), num("y2")]];
      } else {
        var dm = /\bd="([^"]*)"/.exec(at);
        if (dm) {
          var pe = pathExtent(dm[1]);
          if (pe) pts = [[pe[0], pe[1]], [pe[2], pe[3]]];
        }
      }
      pts = pts.filter(function (p) { return isFinite(p[0]) && isFinite(p[1]); });
      if (!pts.length) continue;

      if (isWire) {
        for (var w1 = 0; w1 + 1 < pts.length; w1++) {
          wires.push({ a: [pts[w1][0], -pts[w1][1]], b: [pts[w1 + 1][0], -pts[w1 + 1][1]] });
        }
        continue;
      }
      if (inPart && innermost !== "part_pin" && innermost !== "part_attr") {
        // Large symbols draw their pin stubs inline in the part group instead of
        // wrapping them in <g c_partid="part_pin">. Those carry class="pin-bar";
        // including them inflates the body box by the pin length on every side.
        var isPinBar = /class="pin-bar"/.test(at);
        if (!isPinBar) {
          for (var q = 0; q < pts.length; q++) parts[inPart].pts.push(pts[q]);
        }
      }
    }

    // Part groups are returned anonymously. Mapping them by the designator text
    // inside the group is unreliable: a big IC also contains pin names such as
    // "CC1" / "D1" / "G1" that match the designator pattern, and whichever comes
    // first wins — which is exactly why U2/Q1/Q2 never resolved. The caller
    // instead pairs a group with a component whose anchor point falls inside it.
    var groups = [];
    for (var k in parts) {
      var rec = parts[k];
      if (rec.pts.length < 2) continue;
      var x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
      for (var p2 = 0; p2 < rec.pts.length; p2++) {
        var pp = rec.pts[p2];
        if (pp[0] < x0) x0 = pp[0];
        if (pp[0] > x1) x1 = pp[0];
        if (pp[1] < y0) y0 = pp[1];
        if (pp[1] > y1) y1 = pp[1];
      }
      if (x1 <= x0 || y1 <= y0) continue;
      groups.push({ rect: [x0, -y1, x1, -y0] });
    }
    return { groups: groups, wires: wires };
  }

  /**
   * Bounding boxes of net symbols (net ports and net flags).
   *
   * EasyEDA puts c_partid="netport" / "netflag" on the enclosing <g>, not on the
   * individual shapes, so the geometry has to be attributed through the group
   * stack. One box per net-symbol group.
   */
  function parseNetSymbolBoxes(svg) {
    var groups = {};
    var order = [];
    var stack = [];
    var gid = 0;

    var tagRe = /<(\/?)(g|polyline|polygon|path|rect|line)\b([^>]*?)\/?>/g;
    var m;
    while ((m = tagRe.exec(svg))) {
      var closing = m[1] === "/";
      var tag = m[2];
      var at = m[3];

      if (tag === "g") {
        if (closing) { if (stack.length) stack.pop(); continue; }
        var pm = /c_partid="([^"]*)"/.exec(at);
        var kind = pm ? pm[1] : null;
        var entry = { kind: kind, id: null };
        if (kind === "netport" || kind === "netflag") {
          gid += 1;
          entry.id = gid;
          groups[gid] = { kind: kind, pts: [] };
          order.push(gid);
        }
        stack.push(entry);
        if (/\/\s*$/.test(at) && stack.length) stack.pop();
        continue;
      }
      if (closing) continue;

      // which net-symbol group (if any) encloses this shape?
      var owner = null;
      for (var s = stack.length - 1; s >= 0; s--) {
        if (stack[s].id) { owner = stack[s].id; break; }
      }
      if (!owner) continue;

      var num = function (k) {
        var mm = new RegExp("\\b" + k + '="(-?[\\d.]+)"').exec(at);
        return mm ? Number(mm[1]) : null;
      };
      var pts = [];

      if (tag === "polyline" || tag === "polygon") {
        var pmm = /points="([^"]*)"/.exec(at);
        if (pmm) {
          var nums = pmm[1].match(/-?\d+(?:\.\d+)?(?:e-?\d+)?/g) || [];
          for (var i = 0; i + 1 < nums.length; i += 2) pts.push([Number(nums[i]), Number(nums[i + 1])]);
        }
      } else if (tag === "rect") {
        var x = num("x"), y = num("y"), w = num("width"), h = num("height");
        if (x !== null && y !== null && w !== null && h !== null) {
          pts = [[x, y], [x + w, y + h]];
        }
      } else if (tag === "line") {
        var x1 = num("x1"), y1 = num("y1"), x2 = num("x2"), y2 = num("y2");
        if (x1 !== null && y1 !== null && x2 !== null && y2 !== null) pts = [[x1, y1], [x2, y2]];
      } else {
        var dm = /\bd="([^"]*)"/.exec(at);
        if (dm) {
          var pe2 = pathExtent(dm[1]);
          if (pe2) pts = [[pe2[0], pe2[1]], [pe2[2], pe2[3]]];
        }
      }
      for (var p = 0; p < pts.length; p++) groups[owner].pts.push(pts[p]);
    }

    var out = [];
    for (var o = 0; o < order.length; o++) {
      var g = groups[order[o]];
      if (g.pts.length < 2) continue;
      var minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
      for (var q = 0; q < g.pts.length; q++) {
        if (g.pts[q][0] < minX) minX = g.pts[q][0];
        if (g.pts[q][0] > maxX) maxX = g.pts[q][0];
        if (g.pts[q][1] < minY) minY = g.pts[q][1];
        if (g.pts[q][1] > maxY) maxY = g.pts[q][1];
      }
      if (maxX <= minX || maxY <= minY) continue;
      var segs = [];
      for (var s2 = 0; s2 + 1 < g.pts.length; s2++) {
        segs.push([g.pts[s2], g.pts[s2 + 1]]);
      }
      out.push({ kind: g.kind, rect: [minX, -maxY, maxX, -minY], segs: segs.map(function (sg) {
        return [[sg[0][0], -sg[0][1]], [sg[1][0], -sg[1][1]]];
      }) });
    }
    return out;
  }

  /**
   * Designator / part value text sitting on a wire.
   *
   * Net labels are excluded on purpose: a net label attaches to a wire, so its
   * text belongs there. This is about a part's own silkscreen text landing on
   * a wire, which is what the rule is for.
   */
  function checkTextOverWire(texts, wires, bodies) {
    var out = [];
    if (!wires || !wires.length) return out;
    for (var i = 0; i < texts.length; i++) {
      var t = texts[i];
      if (t.owner !== "part_attr") continue;   // net labels are not silkscreen
      // Pin names and pin numbers are drawn beside the pins, on the very wires
      // they name. `inPinGroup` is the reliable signal: the text element itself
      // always claims c_partid="part_attr".
      if (t.inPinGroup) continue;
      if (t.text.length < 3) continue;

      // Text tucked against a symbol is a pin name or a designator on its own
      // part. Those legitimately sit next to the pin wires; this rule is about
      // text left out in open space on top of a wire.
      var nearBody = false;
      for (var b = 0; b < bodies.length && !nearBody; b++) {
        if (boxOverlap(t.box, bodies[b].rect, 1.5)) nearBody = true;
      }
      if (nearBody) continue;

      for (var j = 0; j < wires.length; j++) {
        // no shrink: a text box is only ~5 units tall and the wire usually runs\n        // along its baseline edge, which a shrink would hide\n        if (!segHitsRect(wires[j].a, wires[j].b, t.box, 0)) continue;
        out.push({
          kind: "TXT-WIRE",
          refs: [t.text, wires[j].net || "?"],
          rect: t.box,
          msg: '丝印压导线："' + t.text + '" 被导线从中间穿过' +
               (wires[j].net ? "（网络 " + wires[j].net + "）" : "") +
               " " + fmt(t.box),
        });
        break;
      }
    }
    return out;
  }

  /** How much of segment a-b lies inside rect, in units. */
  function segRectOverlapLength(a, b, r, shrink) {
    var s = shrink || 0;
    var rect = [r[0] + s, r[1] + s, r[2] - s, r[3] - s];
    if (rect[2] <= rect[0] || rect[3] <= rect[1]) return 0;
    var t = clipSeg(a, b, rect);
    if (!t) return 0;
    var len = Math.hypot(b[0] - a[0], b[1] - a[1]);
    return (t[1] - t[0]) * len;
  }

  function clipSeg(a, b, rect) {
    var x0 = rect[0], y0 = rect[1], x1 = rect[2], y1 = rect[3];
    var dx = b[0] - a[0], dy = b[1] - a[1];
    var t0 = 0, t1 = 1;
    var edges = [[-dx, a[0] - x0], [dx, x1 - a[0]], [-dy, a[1] - y0], [dy, y1 - a[1]]];
    for (var i = 0; i < edges.length; i++) {
      var p = edges[i][0], q = edges[i][1];
      if (p === 0) {
        if (q < 0) return null;
      } else {
        var t = q / p;
        if (p < 0) { if (t > t1) return null; if (t > t0) t0 = t; }
        else { if (t < t0) return null; if (t < t1) t1 = t; }
      }
    }
    return t0 <= t1 ? [t0, t1] : null;
  }

  /**
   * A wire running through a component body — the component is drawn lying on
   * top of the wire.
   *
   * Wires come from the exported vector drawing, not from
   * sch_PrimitiveWire.line: those two disagree on some nets (the API reported
   * (873,626)-(812,682) where the page renders (873,626)-(812,626)), and this
   * check has to judge what is actually drawn.
   */
  function checkWireThroughSymbol(svgWires, bodies) {
    var out = [];
    if (!svgWires || !svgWires.length) return out;
    var MIN_INTRUSION = 3;   // ignore a wire that only grazes an edge
    for (var i = 0; i < bodies.length; i++) {
      var body = bodies[i];
      // A single-terminal part (test point, probe pad, mounting hole) is a pad ON
      // the net: the wire is supposed to run into its symbol. That is not a
      // component lying on a wire.
      if (body.pins && body.pins.length <= 1) continue;
      for (var j = 0; j < svgWires.length; j++) {
        var w = svgWires[j];
        var inside = segRectOverlapLength(w.a, w.b, body.rect, 1.0);
        if (inside < MIN_INTRUSION) continue;
        // A wire that terminates on the body edge is a pin connection, not a
        // component lying on the wire.
        var endA = w.a[0] > body.rect[0] - 2 && w.a[0] < body.rect[2] + 2 &&
                   w.a[1] > body.rect[1] - 2 && w.a[1] < body.rect[3] + 2;
        var endB = w.b[0] > body.rect[0] - 2 && w.b[0] < body.rect[2] + 2 &&
                   w.b[1] > body.rect[1] - 2 && w.b[1] < body.rect[3] + 2;
        if (endA || endB) continue;
        out.push({
          kind: "SYM-WIRE",
          refs: [body.ref],
          rect: body.rect,
          msg: "器件压导线：" + body.ref + " 本体被一段导线穿过 " + fmt(body.rect) +
               "（落入 " + inside.toFixed(1) + " 单位）",
        });
        break;
      }
    }
    return out;
  }

  /**
   * Any two drawn texts overlapping each other.
   *
   * Distinct from the net-name rule: this covers designators and part values
   * too, which is where the familiar "R21" sitting on "0R" clutter comes from.
   * Pin names are excluded — they are packed by the symbol author on purpose.
   */
  function checkTextOverlap(texts) {
    var out = [];
    var list = [];
    for (var i = 0; i < texts.length; i++) {
      var t = texts[i];
      if (t.inPinGroup) continue;
      if (t.owner && FRAME_OWNERS[t.owner]) continue;
      if (t.text.length < 2) continue;
      list.push(t);
    }
    for (var a = 0; a < list.length; a++) {
      for (var b = a + 1; b < list.length; b++) {
        var it = intersect(list[a].box, list[b].box);
        if (!it) continue;
        var ia = (it[2] - it[0]) * (it[3] - it[1]);
        var aa = (list[a].box[2] - list[a].box[0]) * (list[a].box[3] - list[a].box[1]);
        var ba = (list[b].box[2] - list[b].box[0]) * (list[b].box[3] - list[b].box[1]);
        if (aa <= 0 || ba <= 0) continue;
        var ratio = ia / Math.min(aa, ba);
        if (ratio < 0.35) continue;   // a corner clip is not "unreadable"
        out.push({
          kind: "TXT-TXT",
          refs: [list[a].text, list[b].text],
          rect: it,
          msg: '文字互相重叠："' + list[a].text + '" 与 "' + list[b].text +
               '" 重叠 ' + Math.round(ratio * 100) + "% " + fmt(it),
        });
      }
    }
    return out;
  }

  /**
   * Parse an SVG path `d` attribute into an extent.
   *
   * Handles absolute AND relative commands. Treating the numbers of a relative
   * command as absolute coordinates inflates the bounding box enormously — a
   * test-point symbol whose path used `l`/`v` came out as large as the page and
   * produced a false "device overlap".
   */
  function pathExtent(d) {
    var tok = /([MmLlHhVvCcSsQqTtAaZz])|(-?\d*\.?\d+(?:[eE][-+]?\d+)?)/g;
    var x = 0, y = 0;          // current point
    var sx = 0, sy = 0;        // subpath start
    var minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    var cmd = null;
    var nums = [];

    function note(px, py) {
      if (px < minX) minX = px;
      if (px > maxX) maxX = px;
      if (py < minY) minY = py;
      if (py > maxY) maxY = py;
    }

    var m;
    while ((m = tok.exec(d))) {
      if (m[1]) {
        cmd = m[1];
        nums = [];
        if (cmd === "Z" || cmd === "z") { x = sx; y = sy; note(x, y); }
        continue;
      }
      nums.push(Number(m[2]));
      if (!cmd) continue;

      var rel = cmd === cmd.toLowerCase();
      var C = cmd.toUpperCase();

      // consume complete parameter groups as they arrive
      var need = { M: 2, L: 2, T: 2, H: 1, V: 1, C: 6, S: 4, Q: 4, A: 7 }[C];
      if (!need || nums.length < need) continue;

      var a = nums.slice(0, need);
      nums = nums.slice(need);

      if (C === "H") {
        x = rel ? x + a[0] : a[0];
        note(x, y);
      } else if (C === "V") {
        y = rel ? y + a[0] : a[0];
        note(x, y);
      } else if (C === "M" || C === "L" || C === "T") {
        x = rel ? x + a[0] : a[0];
        y = rel ? y + a[1] : a[1];
        if (C === "M") { sx = x; sy = y; }
        note(x, y);
      } else if (C === "C") {
        var c1x = rel ? x + a[0] : a[0], c1y = rel ? y + a[1] : a[1];
        var c2x = rel ? x + a[2] : a[2], c2y = rel ? y + a[3] : a[3];
        var ex = rel ? x + a[4] : a[4], ey = rel ? y + a[5] : a[5];
        note(c1x, c1y); note(c2x, c2y); note(ex, ey);
        x = ex; y = ey;
      } else if (C === "S" || C === "Q") {
        var qx = rel ? x + a[0] : a[0], qy = rel ? y + a[1] : a[1];
        var xe = rel ? x + a[2] : a[2], ye = rel ? y + a[3] : a[3];
        note(qx, qy); note(xe, ye);
        x = xe; y = ye;
      } else if (C === "A") {
        var ax = rel ? x + a[5] : a[5], ay = rel ? y + a[6] : a[6];
        note(ax, ay);
        x = ax; y = ay;
      }

      // an M followed by more pairs behaves like L
      if (C === "M") cmd = rel ? "l" : "L";
    }

    if (minX === Infinity) return null;
    return [minX, minY, maxX, maxY];
  }

  /**
   * Merge the two body sources into the list the checks use.
   *
   * The DRAWN outline wins over `bodyBBox`. `bodyBBox` is derived from source
   * data and drifts on some symbols: a test point whose drawn shape sits at
   * y 635..648 was reported by bodyBBox at y 616..635, which made it "overlap"
   * a resistor 20 units away. Since the rule is about what the drawing LOOKS
   * like, the drawing is the authority.
   *
   * Pins always come from bodyBBox (the SVG carries no pin semantics), so a part
   * whose body came from the drawing keeps its pin positions.
   */
  function buildBodies(collected, svgData) {
    var drawn = svgData ? bodyFromGroups(collected.allParts, svgData.partGroups) : {};
    var byBodyBBox = {};
    for (var i = 0; i < collected.bodies.length; i++) {
      byBodyBBox[collected.bodies[i].ref] = collected.bodies[i];
    }

    var out = [];
    var seen = {};
    for (var ap = 0; ap < collected.allParts.length; ap++) {
      var ref = collected.allParts[ap].ref;
      if (seen[ref]) continue;
      seen[ref] = 1;
      var pins = byBodyBBox[ref] ? byBodyBBox[ref].pins : [];
      if (drawn[ref]) {
        out.push({ ref: ref, rect: drawn[ref], pins: pins,
                   from: byBodyBBox[ref] ? "drawn" : "drawn-only" });
      } else if (byBodyBBox[ref]) {
        out.push({ ref: ref, rect: byBodyBBox[ref].rect, pins: pins, from: "bodyBBox" });
      }
    }
    return out;
  }

  /**
   * Text touching a net symbol (net port or net flag).
   * A net symbol's own name is skipped; anything else landing on the shape is
   * reported, which is the "value text must not touch the net symbol" rule.
   */
  function checkTextOverNetSymbol(texts, netSyms) {
    var out = [];
    if (!netSyms || !netSyms.length) return out;
    for (var i = 0; i < texts.length; i++) {
      var t = texts[i];
      if (t.owner && FRAME_OWNERS[t.owner]) continue;
      if (t.text.length < 2) continue;
      for (var j = 0; j < netSyms.length; j++) {
        var it = intersect(t.box, netSyms[j].rect);
        if (!it) continue;

        // A symbol's name drawn INSIDE its shape is the normal rendering.
        var ta = (t.box[2] - t.box[0]) * (t.box[3] - t.box[1]);
        var ia = (it[2] - it[0]) * (it[3] - it[1]);
        if (ta > 0 && ia / ta >= 0.9) continue;

        // The bounding box of a net symbol is mostly empty space, so test the
        // DRAWN segments: text crossing an outline is the defect.
        var touches = false;
        var segs = netSyms[j].segs || [];
        for (var k3 = 0; k3 < segs.length; k3++) {
          if (segHitsRect(segs[k3][0], segs[k3][1], t.box, 0)) { touches = true; break; }
        }
        if (!touches) continue;

        // A corner clip is not "text on the symbol". Measured on a real page:
        //   VC1          overlaps 1 x 3 units of a 10 x 40 port  -> noise
        //   400nF/...    overlaps 10 x 5.2 units, spanning the port width -> real
        // So require the text to cut ACROSS the symbol and to go in deep enough.
        var symW = netSyms[j].rect[2] - netSyms[j].rect[0];
        var symH = netSyms[j].rect[3] - netSyms[j].rect[1];
        var ow = it[2] - it[0], oh = it[3] - it[1];
        var crossesAcross = (ow >= symW * 0.8) || (oh >= symH * 0.8);
        var deepEnough = (ow >= 2) && (oh >= 1.5);
        if (!crossesAcross || !deepEnough) continue;
        out.push({
          kind: "TXT-NET",
          refs: [t.text, netSyms[j].kind],
          textId: t.svgId,
          rect: t.box,
          msg: '文字压网络符号："' + t.text + '" 碰到 ' +
               (netSyms[j].kind === "netport" ? "网络端口" : "网络标识") +
               " 图形 " + fmt(netSyms[j].rect),
        });
        break;
      }
    }
    return out;
  }

  /**
   * Pair each component with the drawn part group that contains its anchor.
   * The smallest containing group wins, so a nested symbol does not steal a
   * large neighbour's box.
   */
  function bodyFromGroups(allParts, groups) {
    var byRef = {};
    if (!groups || !groups.length) return byRef;
    for (var i = 0; i < allParts.length; i++) {
      var part = allParts[i];
      var best = null;
      var bestArea = Infinity;
      for (var g = 0; g < groups.length; g++) {
        var r = groups[g].rect;
        if (!(part.x >= r[0] - 1 && part.x <= r[2] + 1 &&
              part.y >= r[1] - 1 && part.y <= r[3] + 1)) continue;
        var a = (r[2] - r[0]) * (r[3] - r[1]);
        if (a < bestArea) { bestArea = a; best = r; }
      }
      if (best) byRef[part.ref] = best;
    }
    return byRef;
  }
  // ---------------------------------------------------------------- checks

  function checkBodies(bodies) {
    var out = [];
    for (var i = 0; i < bodies.length; i++) {
      for (var j = i + 1; j < bodies.length; j++) {
        // Two single-terminal pads (test points, probe pads) placed on adjacent
        // grid steps have overlapping symbol loops by construction: the loop is
        // ~17 units across while the grid pitch is 10. Their pads are distinct,
        // so "bodies overlap" is not a defect between them.
        var pi = bodies[i].pins ? bodies[i].pins.length : 0;
        var pj = bodies[j].pins ? bodies[j].pins.length : 0;
        if (pi <= 1 && pj <= 1) continue;
        if (boxOverlap(bodies[i].rect, bodies[j].rect, SHRINK)) {
          out.push({ kind: "SYM-SYM", refs: [bodies[i].ref, bodies[j].ref],
                     rect: bodies[i].rect,
                     msg: "器件重叠：" + bodies[i].ref + " 与 " + bodies[j].ref });
        }
      }
    }
    return out;
  }

  /**
   * Text drawn across a symbol body.
   *
   * Calibrated against a real page (83 raw box overlaps, nearly all legitimate):
   *   pin names   D1/D2/G1/S1   widthRatio 1.00  -> text fits inside the body
   *   designators C18/R13       heightRatio 0.20 -> grazing the body edge
   *   real defect LED1          widthRatio 0.62, heightRatio 1.00 -> the text is
   *                             WIDER than the symbol and passes through it
   *
   * So the signature is "sticks out along the text direction AND overlaps deeply
   * across it". That keeps pin names and edge-sitting designators out.
   */
  function checkTextOverSymbol(texts, bodies) {
    var out = [];
    for (var i = 0; i < texts.length; i++) {
      var t = texts[i];
      if (t.owner && FRAME_OWNERS[t.owner]) continue;

      // 1-4 char texts are pin numbers and short designators; they sit on the
      // symbol by design and are not what this rule is for.
      if (t.text.length < 5) continue;
      var vertical = Math.abs(((t.angle % 180) + 180) % 180 - 90) < 1;
      for (var j = 0; j < bodies.length; j++) {
        var it = intersect(t.box, bodies[j].rect);
        if (!it) continue;

        var tw = t.box[2] - t.box[0], th = t.box[3] - t.box[1];
        var iw = it[2] - it[0], ih = it[3] - it[1];
        if (tw <= 0 || th <= 0) continue;

        var bodyW = bodies[j].rect[2] - bodies[j].rect[0];
        var bodyH = bodies[j].rect[3] - bodies[j].rect[1];

        // along = direction the text runs; cross = perpendicular
        var alongRatio = vertical ? (ih / th) : (iw / tw);
        var crossRatio = vertical ? (iw / tw) : (ih / th);

        // Case A: the text cuts ACROSS the symbol.
        //
        // Three conditions, all needed. Measured cases:
        //   "NCD0603R1" over an LED  : overlap spans the whole symbol width, deep
        //   "BAT_STAT1" beside its own symbol : overlap is 8 of 22 units wide,
        //        i.e. the designator merely touches the edge — normal drawing
        // So the overlap must reach most of the symbol's extent, not just clip it.
        var spanAlong = vertical ? bodyH : bodyW;
        var extentAlong = vertical ? ih : iw;
        var coversSymbol = spanAlong > 0 && (extentAlong / spanAlong) >= 0.6;
        if (alongRatio < 0.85 && crossRatio >= 0.5 && coversSymbol) {
          out.push({
            kind: "TXT-SYM",
            refs: [t.text, bodies[j].ref],
            textId: t.svgId,
            rect: t.box,
            msg: '文字压器件："' + t.text + '" 穿过 ' + bodies[j].ref +
                 " 本体 " + fmt(t.box) +
                 "（文字伸出符号 " + Math.round((1 - alongRatio) * 100) + "%）",
          });
          break;
        }

        // Case B: the text sits entirely inside the body of a SMALL part, where
        // squeezing it in is what makes the drawing unreadable (a value such as
        // "100K" dropped into a resistor rectangle).
        //
        // Measured on this page: an IC part number inside a 50x50 symbol covers
        // 87% of its width, while pin names cover 22%. Ratio alone therefore
        // cannot separate them — body SIZE can: a big symbol has room for its
        // part number, a passive does not.
        var contained = (iw * ih) / (tw * th);
        var textW = vertical ? th : tw;
        var textH = vertical ? tw : th;
        var spanW = vertical ? bodyH : bodyW;
        var spanH = vertical ? bodyW : bodyH;
        var smallPart = (bodyW * bodyH) <= SMALL_PART_AREA;
        if (smallPart && contained >= 0.9 &&
            (textW / (spanW || 1) >= 0.5 || textH / (spanH || 1) >= 0.5)) {
          out.push({
            kind: "TXT-SYM",
            refs: [t.text, bodies[j].ref],
            textId: t.svgId,
            rect: t.box,
            msg: '文字压器件："' + t.text + '" 完整落在 ' + bodies[j].ref +
                 " 本体内部 " + fmt(t.box),
          });
          break;
        }
      }
    }
    return out;
  }

  /** Two net names drawn on top of each other. */
  function checkLabelOverlap(texts) {
    var labels = [];
    for (var i = 0; i < texts.length; i++) {
      var o = texts[i].owner;
      if (o && PIN_TEXT_OWNERS[o]) continue;
      if (o && FRAME_OWNERS[o]) continue;
      if (o === "part" || o === "part_attr") continue;
      labels.push(texts[i]);
    }
    var out = [];
    for (var a = 0; a < labels.length; a++) {
      for (var b = a + 1; b < labels.length; b++) {
        if (!boxOverlap(labels[a].box, labels[b].box, SHRINK)) continue;
        out.push({ kind: "LBL-LBL", refs: [labels[a].text, labels[b].text],
                   rect: labels[a].box,
                   msg: '网络名重叠："' + labels[a].text + '" 与 "' + labels[b].text +
                        '" ' + fmt(labels[a].box) });
      }
    }
    return out;
  }

  /**
   * A wire end that reaches nothing.
   *
   * A wire that carries a net name is NOT dangling: naming it is exactly how a
   * net is declared, whether the connection is a connector, an off-page port or
   * an implicit same-name net elsewhere. Only a wire with no net AND no
   * physical attachment is a real stray.
   */
  /**
   * A free text that NAMES A NET.
   *
   * EasyEDA renders a net label for every wire that carries a net name, and those
   * labels are plain free text. They must never touch a symbol body, a pin name,
   * a pin number, or another net label — touching is already a defect, unlike
   * value text inside an IC where a partial overlap is normal.
   */
  function isNetLabelText(t) {
    if (!t || !t.text) return false;
    if (t.inPinGroup || t.inPartGroup || t.inNetGroup) return false;
    var s = String(t.text).trim();
    if (!s || s.length > 20) return false;
    if (/^\d+$/.test(s)) return false;              // page / sheet frame numbers
    return /^[A-Za-z0-9_+#\-\/.$]+$/.test(s);       // net names: no spaces, no CJK
  }

  function isPinText(t) {
    return !!(t && (t.inPinGroup || t.owner === "pin"));
  }

  /** Part designator / value text (not pin text, not net symbol text). */
  function isPartAttrText(t) {
    if (!t || !t.text) return false;
    if (isPinText(t) || t.inNetGroup) return false;
    return !!(t.inPartGroup || t.owner === "part");
  }

  /**
   * Net-label legibility. Zero tolerance on purpose:
   *  - LBL-SYM  net name touching a symbol body
   *  - LBL-PIN  net name touching a pin name or pin number
   *  - LBL-LBL  two net names overlapping
   *
   * The general text rules use a "covered enough to matter" threshold, which is
   * right for value text inside an IC but wrong for a net name: a net name that
   * clips the corner of a body or a pin number is already misread.
   */
  /** Do two segments cross at an interior point of both? */
  function segCrossesStrict(a, b, c, d, tol) {
    var t = tol || 0.5;
    function ccw(p, q, r) {
      return (r[1] - p[1]) * (q[0] - p[0]) - (q[1] - p[1]) * (r[0] - p[0]);
    }
    var d1 = ccw(c, d, a), d2 = ccw(c, d, b), d3 = ccw(a, b, c), d4 = ccw(a, b, d);
    var proper = ((d1 > 0) !== (d2 > 0)) && ((d3 > 0) !== (d4 > 0));
    if (!proper) return false;
    function near(p, q) {
      return Math.abs(p[0] - q[0]) <= t && Math.abs(p[1] - q[1]) <= t;
    }
    if (near(a, c) || near(a, d) || near(b, c) || near(b, d)) return false;
    return true;
  }

  /**
   * Net symbol (ground / power flag) drawn geometry crossing a wire.
   *
   * A flag must point AWAY from the wire that feeds it. When the orientation is
   * wrong its bars sit across the wire and the wire appears to run through the
   * symbol - which is also what happens when a flag is dropped on top of a wire.
   */
  function checkNetSymbolOverWire(netSyms, svgWires) {
    var out = [];
    if (!netSyms || !netSyms.length || !svgWires || !svgWires.length) return out;
    for (var i = 0; i < netSyms.length; i++) {
      var segs = netSyms[i].segs || [];
      for (var s1 = 0; s1 < segs.length; s1++) {
        for (var w = 0; w < svgWires.length; w++) {
          if (segCrossesStrict(segs[s1][0], segs[s1][1],
                               svgWires[w].a, svgWires[w].b, 0.5)) {
            out.push({
              kind: "FLAG-WIRE",
              refs: [netSyms[i].kind],
              rect: netSyms[i].rect,
              msg: "网络符号图形压导线：" + netSyms[i].kind + " 的线条穿过导线 " +
                   fmt([svgWires[w].a[0], svgWires[w].a[1], svgWires[w].b[0], svgWires[w].b[1]]) +
                   "（符号朝向应与导线方向一致、向外延伸）",
            });
            s1 = segs.length;   // one report per symbol is enough
            break;
          }
        }
      }
    }
    return out;
  }

  function checkNetLabelLegibility(texts, bodies, netSyms) {
    var out = [];
    var labels = [];
    for (var i = 0; i < texts.length; i++) {
      if (isNetLabelText(texts[i])) labels.push(texts[i]);
    }
    if (!labels.length) return out;

    var TOUCH = 0.6;   // ignore sub-pixel adjacency only

    for (var a = 0; a < labels.length; a++) {
      var la = labels[a];
      var boxA = shrinkBox(la.box, -TOUCH);

      for (var b = 0; b < (bodies || []).length; b++) {
        if (!intersect(boxA, bodies[b].rect)) continue;
        out.push({
          kind: "LBL-SYM", refs: [la.text, bodies[b].ref], rect: la.box,
          msg: "网络名压器件：" + la.text + " 碰到 " + bodies[b].ref + " 本体 " + fmt(la.box),
        });
      }

      for (var p = 0; p < texts.length; p++) {
        if (!isPinText(texts[p])) continue;
        if (!intersect(boxA, texts[p].box)) continue;
        out.push({
          kind: "LBL-PIN", refs: [la.text, texts[p].text], rect: la.box,
          msg: "网络名压引脚编号：" + la.text + " 碰到引脚文字 \"" + texts[p].text +
               "\" " + fmt(texts[p].box),
        });
      }

      for (var r2 = 0; r2 < texts.length; r2++) {
        if (!isPartAttrText(texts[r2])) continue;
        if (!intersect(boxA, texts[r2].box)) continue;
        out.push({
          kind: "LBL-ATTR", refs: [la.text, texts[r2].text], rect: la.box,
          msg: "网络名压位号/参数：\"" + la.text + "\" 碰到文字 \"" + texts[r2].text +
               "\" " + fmt(texts[r2].box),
        });
      }

      for (var ns = 0; ns < (netSyms || []).length; ns++) {
        var segs = netSyms[ns].segs || [];
        var hitSym = false;
        for (var sk = 0; sk < segs.length && !hitSym; sk++) {
          if (segHitsRect(segs[sk][0], segs[sk][1], boxA, 0)) hitSym = true;
        }
        if (!hitSym) continue;
        out.push({
          kind: "LBL-NETSYM", refs: [la.text], rect: la.box,
          msg: "网络名压网络符号图形：\"" + la.text + "\" 碰到 " + netSyms[ns].kind +
               " 的线条 " + fmt(la.box),
        });
      }

      for (var n2 = 0; n2 < texts.length; n2++) {
        // the raw owner is the SVG c_partid ("netflag"/"netport"); describe()
        // normalises those to "netsym", lint() sees the raw value
        var nOwn = texts[n2].owner;
        if (!texts[n2].inNetGroup &&
            nOwn !== "netsym" && nOwn !== "netflag" && nOwn !== "netport") continue;
        if (!intersect(boxA, texts[n2].box)) continue;
        out.push({
          kind: "LBL-NET", refs: [la.text, texts[n2].text], rect: la.box,
          msg: "网络名压网络符号名：\"" + la.text + "\" 碰到 \"" + texts[n2].text +
               "\" " + fmt(texts[n2].box),
        });
      }

      for (var q = a + 1; q < labels.length; q++) {
        var lb = labels[q];
        if (la.text === lb.text && (Math.abs(la.x - lb.x) > 2 || Math.abs(la.y - lb.y) > 2)) {
          // same name far apart is fine (one label per wire end)
        }
        if (!intersect(boxA, lb.box)) continue;
        out.push({
          kind: "LBL-LBL", refs: [la.text, lb.text], rect: la.box,
          msg: "网络名互相重叠：\"" + la.text + "\" 与 \"" + lb.text + "\" " + fmt(lb.box),
        });
      }
    }
    return out;
  }

  /**
   * A part's own designator / value text overlapping a pin name or pin number.
   * Measured case: a module's value string ran across its GND pin and its GND
   * net label, making both unreadable.
   */
  /**
   * Net-symbol name text over another net symbol's drawing (e.g. two ground
   * flags placed close, so one "GND" lands on the other's bars).
   */
  function checkNetSymNameOverSymbol(texts, netSyms) {
    var out = [];
    if (!netSyms || !netSyms.length) return out;
    for (var i = 0; i < texts.length; i++) {
      var t = texts[i];
      var own = t.owner;
      if (!t.inNetGroup && own !== "netsym" && own !== "netflag" && own !== "netport") continue;
      if (!t.text || t.text.length < 2) continue;
      for (var j = 0; j < netSyms.length; j++) {
        var segs = netSyms[j].segs || [];
        var hit = false;
        for (var k = 0; k < segs.length; k++) {
          if (segHitsRect(segs[k][0], segs[k][1], t.box, 0)) { hit = true; break; }
        }
        if (!hit) continue;
        // its own symbol is drawn around its own name; skip when the text sits
        // inside the box it belongs to
        if (segHitsRect([t.box[0], t.box[1]], [t.box[2], t.box[1]], netSyms[j].rect, 0)) continue;
        out.push({
          kind: "NET-NAME-OVER-NET", refs: [t.text], rect: t.box,
          msg: "接地符号名压到另一个网络符号图形：\"" + t.text + "\" " + fmt(t.box),
        });
      }
    }
    return out;
  }

  function checkAttrOverPinText(texts) {
    var out = [];
    var attrs = [];
    for (var i = 0; i < texts.length; i++) {
      if (isPartAttrText(texts[i])) attrs.push(texts[i]);
    }
    if (!attrs.length) return out;

    for (var a = 0; a < attrs.length; a++) {
      var boxA = shrinkBox(attrs[a].box, -0.6);
      for (var p = 0; p < texts.length; p++) {
        if (!isPinText(texts[p])) continue;
        if (!intersect(boxA, texts[p].box)) continue;
        out.push({
          kind: "ATTR-PIN", refs: [attrs[a].text, texts[p].text], rect: attrs[a].box,
          msg: "位号/参数压引脚文字：\"" + attrs[a].text + "\" 碰到引脚文字 \"" +
               texts[p].text + "\" " + fmt(texts[p].box),
        });
      }
    }
    return out;
  }

  /**
   * A GND net label next to a ground symbol is redundant.
   *
   * A ground flag already declares the net, so EasyEDA drawing "GND" on top of it
   * adds nothing and is what makes the label collide with pin numbers and other
   * text. Ground wires therefore get no net name.
   */
  function checkRedundantGndLabel(texts, hasGroundSymbol) {
    var out = [];
    if (!hasGroundSymbol) return out;
    for (var t = 0; t < texts.length; t++) {
      if (!isNetLabelText(texts[t])) continue;
      if (String(texts[t].text).trim().toUpperCase() !== "GND") continue;
      out.push({
        kind: "LBL-GND", refs: ["GND"], rect: texts[t].box,
        msg: "多余的 GND 网络名：该处已有接地符号，不需要再标 GND " + fmt(texts[t].box),
      });
    }
    return out;
  }

  /**
   * A wire that lands in the MIDDLE of a pin's drawn stub, or that crosses it.
   *
   * A pin has a connection point at its outer end and a short stub toward the
   * body. Wiring must approach end-on, at the connection point, along the pin
   * axis. Anything else produces the "T sitting on the pin" look: the wire's end
   * appears to hang on the pin's stub instead of terminating on the pin.
   */
  function checkWireOnPinStub(wires, allStubs) {
    var out = [];
    var stubs = allStubs || [];
    if (!stubs.length) return out;
    var TOL = 1.5;

    function eq(p, q) {
      return Math.abs(p[0] - q[0]) <= TOL && Math.abs(p[1] - q[1]) <= TOL;
    }
    function strictlyInside(p, a, b) {
      // p on segment a-b, but not within TOL of either end
      if (eq(p, a) || eq(p, b)) return false;
      var dx = b[0] - a[0], dy = b[1] - a[1];
      var L2 = dx * dx + dy * dy;
      if (L2 === 0) return false;
      var t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2;
      if (t <= 0 || t >= 1) return false;
      var px = a[0] + t * dx, py = a[1] + t * dy;
      return (p[0] - px) * (p[0] - px) + (p[1] - py) * (p[1] - py) <= TOL * TOL;
    }

    for (var w = 0; w < wires.length; w++) {
      var seg = wires[w];
      var ends = [seg.a, seg.b];
      for (var s1 = 0; s1 < stubs.length; s1++) {
        var A = stubs[s1][0], B = stubs[s1][1];
        var bad = false;
        for (var e = 0; e < 2 && !bad; e++) {
          if (strictlyInside(ends[e], A, B)) bad = true;
        }
        if (!bad) {
          // a wire running across the stub (not collinear) is also wrong
          if (segCrossesStrict(seg.a, seg.b, A, B, 1.0)) bad = true;
        }
        if (!bad) continue;
        out.push({
          kind: "WIRE-PIN-STUB", refs: ["pin"], rect: [A[0] - 6, A[1] - 6, A[0] + 6, A[1] + 6],
          msg: "导线搭在引脚引出线上：导线 " +
               fmt([seg.a[0], seg.a[1], seg.b[0], seg.b[1]]) +
               " 与引脚引出线 " + fmt([A[0], A[1], B[0], B[1]]) +
               " 相交（应从引脚连接点沿引脚轴向引出）",
        });
        break;
      }
    }
    return out;
  }

  function checkDanglingWires(wires, allPins, labelAnchors, allStubs) {
    var out = [];
    var stubs = allStubs || [];
    for (var w = 0; w < wires.length; w++) {
      var seg = wires[w];
      if (seg.net) continue;              // named net -> not stray
      var ends = [seg.a, seg.b];
      for (var e = 0; e < 2; e++) {
        var p = ends[e];
        if (nearPoint(p, allPins, PIN_TOL)) continue;
        // A wire may start at the pin's body-side end and cover the pin stub.
        // That is still an attached wire: the pin's connection point carries the
        // electrical contact. Accept any point along the drawn stub.
        var onStub = false;
        for (var st = 0; st < stubs.length && !onStub; st++) {
          if (pointOnSegment(p, stubs[st][0], stubs[st][1], PIN_TOL)) onStub = true;
        }
        if (onStub) continue;
        if (nearPoint(p, labelAnchors, PIN_TOL)) continue;
        var connected = false;
        for (var o = 0; o < wires.length && !connected; o++) {
          if (o === w) continue;
          if (pointOnSegment(p, wires[o].a, wires[o].b, WIRE_TOL)) connected = true;
        }
        if (!connected) {
          out.push({ kind: "WIRE-DANGLE", refs: ["?"],
                     rect: [p[0] - 4, p[1] - 4, p[0] + 4, p[1] + 4],
                     msg: "游离导线：端点 (" + p[0].toFixed(1) + "," + p[1].toFixed(1) +
                          ") 既没有网络名，也没接到任何引脚、导线或标签" });
        }
      }
    }
    return out;
  }

  // ---------------------------------------------------------------- report

  function fmt(r) {
    return "(" + r[0].toFixed(1) + "," + r[1].toFixed(1) + ")-(" +
           r[2].toFixed(1) + "," + r[3].toFixed(1) + ")";
  }

  /**
   * Markers grouped by rule colour.
   *
   * The rectangle drawn is the COLLISION REGION, not the whole object: a full
   * body box hides where the actual contact is, which is the only thing a person
   * needs to see.
   */
  function markersFor(findings) {
    var byColor = {};
    var seen = {};
    for (var i = 0; i < findings.length; i++) {
      var f = findings[i];
      var key = f.kind + "|" + f.rect.join(",");
      if (seen[key]) continue;
      seen[key] = 1;
      if (!byColor[f.kind]) byColor[f.kind] = [];
      if (f.kind === "WIRE-DANGLE") {
        byColor[f.kind].push({ type: "circle", x: f.rect[0] + 4, y: f.rect[1] + 4, r: 8 });
      } else {
        byColor[f.kind].push({
          type: "rectangle",
          left: f.rect[0], bottom: f.rect[1], right: f.rect[2], top: f.rect[3],
        });
      }
    }
    return byColor;
  }

  var GROUPS = [
    ["SYM-SYM", "器件重叠"],
    ["SYM-WIRE", "器件压导线"],
    ["TXT-SYM", "文字压器件"],
    ["TXT-NET", "文字压网络符号"],
    ["TXT-WIRE", "丝印压导线"],
    ["LBL-LBL", "网络名重叠"],
    ["TXT-TXT", "文字互相重叠"],
    ["WIRE-DANGLE", "游离导线"],
  ];

  function summarize(stats, findings, noBody, textSkipped) {
    var lines = [];
    lines.push("检查器件 " + stats.bodies + " 个" +
               (stats.wires ? "，导线 " + stats.wires + " 段" : "") +
               (stats.texts ? "，文字 " + stats.texts + " 处" : ""));
    lines.push("");

    if (!findings.length) {
      lines.push("未发现问题。");
    } else {
      lines.push("发现 " + findings.length + " 处问题：");
      var shown = 0;
      for (var g = 0; g < GROUPS.length; g++) {
        var kind = GROUPS[g][0];
        var n = 0;
        for (var i = 0; i < findings.length; i++) if (findings[i].kind === kind) n++;
        if (!n) continue;
        lines.push("");
        lines.push("【" + GROUPS[g][1] + "】" + n + " 处");
        for (var j = 0; j < findings.length && shown < 30; j++) {
          if (findings[j].kind !== kind) continue;
          lines.push("  · " + findings[j].msg);
          shown++;
        }
      }
      if (findings.length > shown) {
        lines.push("");
        lines.push("… 另有 " + (findings.length - shown) + " 处，已全部在画布上标出");
      }
    }

    if (textSkipped) {
      lines.push("");
      lines.push("注意：未能导出 SVG 矢量图，文字类检查（文字压器件、网络名重叠）本次跳过。");
    }
    if (noBody.length) {
      lines.push("");
      lines.push("注意：以下 " + noBody.length + " 个器件取不到本体框（多为多子部件符号），本次未参与检查：");
      lines.push("  " + noBody.slice(0, 20).join("、") + (noBody.length > 20 ? " …" : ""));
    }
    return lines.join("\n");
  }

  // ---------------------------------------------------------------- run

  async function runChecks() {
    var collected = await collectBodies();
    var wires = await collectWires();
    var anchors = await collectLabelAnchors();

    var svgData = null;
    try { svgData = await collectTexts(); } catch (e) { svgData = null; }
    var texts = svgData ? svgData.texts : null;

    // The drawn outline is the authority for every body; bodyBBox is only the
    // fallback when a symbol has no SVG group.
    var bodies = buildBodies(collected, svgData);
    var fromSvg = 0;
    for (var bb2 = 0; bb2 < bodies.length; bb2++) {
      if (bodies[bb2].from !== "bodyBBox") fromSvg += 1;
    }
    var svgBodies = svgData ? bodyFromGroups(collected.allParts, svgData.partGroups) : {};
    // Parts that neither source could supply.
    var trulyMissing = collected.noBody.filter(function (rf) { return !svgBodies[rf]; });

    var findings = [];
    findings = findings.concat(checkBodies(bodies));
    if (svgData && svgData.wires) {
      findings = findings.concat(checkWireThroughSymbol(svgData.wires, bodies));
    }
    if (texts) {
      findings = findings.concat(checkTextOverSymbol(texts, bodies));
      findings = findings.concat(checkTextOverNetSymbol(texts, svgData.netSyms));
      if (ENABLE_TEXT_WIRE) {
        findings = findings.concat(checkTextOverWire(texts, wires, bodies));
      }
      findings = findings.concat(checkLabelOverlap(texts));
      findings = findings.concat(checkTextOverlap(texts));
      findings = findings.concat(checkNetLabelLegibility(texts, bodies, svgData.netSyms));
      findings = findings.concat(checkAttrOverPinText(texts));
      findings = findings.concat(checkRedundantGndLabel(texts, collected.hasGndSymbol));
      findings = findings.concat(checkNetSymNameOverSymbol(texts, svgData.netSyms));
      findings = findings.concat(checkNetSymbolOverWire(svgData.netSyms, svgData.wires));
    }
    findings = findings.concat(checkWireOnPinStub(wires, collected.allStubs));
    findings = findings.concat(checkDanglingWires(wires, collected.allPins, anchors, collected.allStubs));

    var marks = markersFor(findings);
    try { await eda.dmt_EditorControl.removeIndicatorMarkers(); } catch (e) {}
    for (var mk in marks) {
      var colour = MARK_COLORS[mk] || { r: 200, g: 60, b: 60, alpha: 255 };
      var width = (mk === "SYM-SYM" || mk === "SYM-WIRE") ? 2 : 1.5;
      await eda.dmt_EditorControl.generateIndicatorMarkers(marks[mk], colour, width, false);
    }

    return {
      findings: findings,
      textSkipped: !texts,
      stats: {
        bodies: bodies.length,
        bodiesFromSvg: fromSvg,
        // refs that neither bodyBBox nor the drawn outline could supply
        bodiesMissing: collected.noBody.filter(function (rf) {
          return !svgBodies[rf];
        }).length,
        missingRefs: collected.noBody.filter(function (rf) {
          return !svgBodies[rf];
        }),
        wires: wires.length,
        texts: texts ? texts.length : 0,
      },
      msg: summarize(
        { bodies: bodies.length, wires: wires.length, texts: texts ? texts.length : 0, fromSvg: fromSvg },
        findings, trulyMissing, !texts),
    };
  }

  // ---------------------------------------------------------------- write

  async function applyFix(textId, x, y, opts) {
    if (!textId || typeof x !== "number" || typeof y !== "number") {
      return { ok: false, error: "需要 textId、x、y" };
    }
    var o = opts || {};
    var patch = { x: Math.round(x), y: Math.round(y) };
    if (typeof o.fontSize === "number") patch.fontSize = o.fontSize;
    if (typeof o.rotation === "number") patch.rotation = o.rotation;
    if (typeof o.alignMode === "number") patch.alignMode = o.alignMode;

    var obs = await collectObstacles();
    var src = null;
    for (var i = 0; i < obs.texts.length; i++) {
      if (obs.texts[i].svgId === textId) { src = obs.texts[i]; break; }
    }
    var verdict = "unknown";
    if (src) {
      var w = src.box[2] - src.box[0];
      var h = src.box[3] - src.box[1];
      var box = [x - w / 2, y - h / 2, x + w / 2, y + h / 2];
      verdict = clashes(box, obs, textId, 1.5) || "clear";
    }

    try {
      var res = await eda.sch_PrimitiveAttribute.modify(textId, patch);
      return { ok: !!res, applied: patch, collisionAfter: verdict };
    } catch (e) {
      return { ok: false, error: String(e && e.message || e) };
    }
  }

  // ---------------------------------------------------------------- ai api
  // ---------------------------------------------------------------- ai api

  /**
   * What an agent needs per rule: how bad it is and what to do about it.
   * A coordinate alone is not actionable; a coordinate plus a fix is.
   */
  var RULE_META = {
    "SYM-SYM": { severity: "BLOCKER", suggestion: "把其中一个器件移开，使两个本体框不再相交" },
    "SYM-WIRE": { severity: "BLOCKER", suggestion: "让导线绕开器件本体，或把器件挪到导线之外" },
    "TXT-SYM": { severity: "WARN", suggestion: "把文字移出符号本体，或改到器件外侧" },
    "TXT-NET": { severity: "WARN", suggestion: "把文字移开网络符号图形，避免横穿" },
    "LBL-LBL": { severity: "WARN", suggestion: "挪开其中一个网络名" },
    "TXT-TXT": { severity: "WARN", suggestion: "挪开其中一段文字，或调整到器件另一侧" },
    "WIRE-DANGLE": { severity: "WARN", suggestion: "给导线命名网络，或删掉这段多余导线" },
    "TXT-WIRE": { severity: "WARN", suggestion: "把文字移离导线" },
  };
  /** Machine-readable rule set. Share it instead of re-deriving thresholds. */
  var RULES = {
    version: 3,
    checks: {
      "SYM-SYM": "器件本体重叠",
      "SYM-WIRE": "器件压导线",
      "TXT-SYM": "文字压器件",
      "TXT-NET": "文字压网络符号",
      "LBL-LBL": "网络名重叠",
      "TXT-TXT": "任意两段文字重叠",
      "WIRE-DANGLE": "游离导线",
      "LBL-SYM": "网络名压器件本体",
      "LBL-PIN": "网络名压引脚编号/引脚名",
      "ATTR-PIN": "位号或参数压引脚文字",
      "LBL-GND": "多余的 GND 网络名",
      "LBL-ATTR": "网络名压位号或参数",
      "LBL-NET": "网络名压网络符号名",
      "LBL-NETSYM": "网络名压网络符号图形",
      "FLAG-WIRE": "网络符号图形压导线（朝向错误或重复放置）",
      "WIRE-PIN-STUB": "导线搭在引脚引出线上（未沿引脚轴向）",
      "NET-NAME-OVER-NET": "接地符号名压其他网络符号",
    },
    thresholds: {
      boxShrink: SHRINK,
      pinTolerance: PIN_TOL,
      wireTolerance: WIRE_TOL,
      smallPartArea: SMALL_PART_AREA,
      textCrossOutRatio: 0.85,
      textCrossDepthRatio: 0.5,
      textInsideContainRatio: 0.9,
      textInsideSpanRatio: 0.5,
      netSymbolSelfContainRatio: 0.9,
      netSymbolCrossRatio: 0.8,
      netSymbolMinDepth: 1.5,
      wireIntrusionMin: 3,
      textWireEnabled: ENABLE_TEXT_WIRE,
    },
    notes: [
      "器件外框优先 bodyBBox，缺失时用 SVG 器件轮廓兜底",
      "导线压器件判定用 SVG 中画出的线，不用 sch_PrimitiveWire.line",
      "文字宽度用 Arial/Helvetica AFM advance（CJK 按全宽 1000/em）",
      "网络符号用真实线段判定，不用矩形包围盒",
      "导线有网络名即不算游离",
    ],
  };

  /** Structured findings for agents. No dialog, no markers. */
  async function lintJSON() {
    var r = await runChecks();
    var counts = {};
    for (var i = 0; i < r.findings.length; i++) {
      var k = r.findings[i].kind;
      counts[k] = (counts[k] || 0) + 1;
    }
    var sevOrder = { BLOCKER: 0, WARN: 1 };
    var list = r.findings.map(function (f, i) {
      var meta = RULE_META[f.kind] || { severity: "WARN", suggestion: "" };
      return {
        id: f.kind + "#" + (i + 1),
        rule: f.kind,
        severity: meta.severity,
        message: f.msg,
        suggestion: meta.suggestion,
        refs: f.refs,
        box: f.rect.map(function (v) { return Math.round(v * 10) / 10; }),
        anchor: [Math.round((f.rect[0] + f.rect[2]) / 2 * 10) / 10,
                 Math.round((f.rect[1] + f.rect[3]) / 2 * 10) / 10],
      };
    });
    // Deterministic order: blockers first, then by top-left position. Re-running
    // the check on an unchanged page must produce an identical list.
    list.sort(function (a, b) {
      var d = (sevOrder[a.severity] || 9) - (sevOrder[b.severity] || 9);
      if (d !== 0) return d;
      if (a.box[1] !== b.box[1]) return b.box[1] - a.box[1];
      if (a.box[0] !== b.box[0]) return a.box[0] - b.box[0];
      return a.rule < b.rule ? -1 : 1;
    });
    return {
      ok: true,
      version: EXT_VERSION,
      summary: (list.length ? list.length + " 处问题" : "未发现问题") +
               "（器件 " + r.stats.bodies + " / 导线 " + r.stats.wires +
               " / 文字 " + r.stats.texts + "）",
      counts: counts,
      findings: list,
      stats: r.stats,
      textSkipped: r.textSkipped,
      rules: RULES,
    };
  }

  async function runCheck() {
    try {
      var r = await runChecks();
      eda.sys_Dialog.showInformationMessage(r.msg, "图面规范检查", "知道了");
      var counts = {};
      for (var i = 0; i < r.findings.length; i++) {
        counts[r.findings[i].kind] = (counts[r.findings[i].kind] || 0) + 1;
      }
      counts.textSkipped = r.textSkipped;
      counts.stats = r.stats;
      return counts;
    } catch (e) {
      var detail = (e && (e.message || e.msg)) || String(e);
      try { eda.sys_Dialog.showInformationMessage("检查失败：\n" + detail, "图面规范检查", "知道了"); } catch (e2) {}
      return { error: detail };
    }
  }

  async function clearMarkers() {
    try {
      await eda.dmt_EditorControl.removeIndicatorMarkers();
      return true;
    } catch (e) {
      return false;
    }
  }

  /**
   * A compact description of the page an agent can read instead of looking at a
   * picture: parts, wire count, net names and the current findings.
   */
  /** Texts on the page with id and box, so a caller can reason about placement. */
  function textsOf(svgData) {
    if (!svgData || !svgData.texts) return [];
    var out = [];
    for (var i = 0; i < svgData.texts.length; i++) {
      var t = svgData.texts[i];
      out.push({
        textId: t.svgId,
        text: t.text,
        box: [Math.round(t.box[0]), Math.round(t.box[1]), Math.round(t.box[2]), Math.round(t.box[3])],
        fontSize: t.fs,
        rotation: t.angle,
        owner: t.inPinGroup ? "pin" : (t.inPartGroup ? "part" : (t.inNetGroup ? "netsym" : "free")),
      });
    }
    return out;
  }

  async function describePage() {

    var collected = await collectBodies();
    var wires = await collectWires();
    var svgData = null;
    try { svgData = await collectTexts(); } catch (e) { svgData = null; }

    var bodies = buildBodies(collected, svgData);
    var svgBodies2 = svgData ? bodyFromGroups(collected.allParts, svgData.partGroups) : {};

    var nets = {};
    for (var w = 0; w < wires.length; w++) {
      var n = wires[w].net || "";
      if (n) nets[n] = (nets[n] || 0) + 1;
    }

    var parts = bodies.map(function (b) {
      return {
        ref: b.ref,
        box: b.rect.map(function (v) { return Math.round(v * 10) / 10; }),
        bodyFrom: b.from,
        pins: b.pins.length,
      };
    }).sort(function (x, y) { return x.ref.localeCompare(y.ref); });

    return {
      version: EXT_VERSION,
      stats: {
        parts: bodies.length,
        wires: wires.length,
        texts: svgData ? svgData.texts.length : 0,
        netSyms: svgData ? svgData.netSyms.length : 0,
      },
      parts: parts,
      nets: Object.keys(nets).sort().map(function (k) { return { name: k, segments: nets[k] }; }),
      // Every text with its id and box. This is DATA, not advice: a caller can
      // reason about where a label belongs using schematic conventions, which the
      // tool does not model. No candidate positions are offered on purpose —
      // geometric guesses would steer a model towards non-standard placement.
      texts: textsOf(svgData),
      missingBody: collected.noBody.filter(function (rf) {
        return !(svgBodies2[rf]);
      }),
    };
  }

  return {
    runCheck: runCheck,
    applyFix: applyFix,
    clearMarkers: clearMarkers,
    lintJSON: lintJSON,
    describePage: describePage,
    getRules: function () { return RULES; },
    getVersion: function () { return EXT_VERSION; },
  };
})();

// Expose the same results to other extensions and to scripted callers, so any
// agent can drive the check without a dialog.
try {
  if (typeof eda !== "undefined" && eda.sys_ExternalApi &&
      typeof eda.sys_ExternalApi.register === "function") {
    eda.sys_ExternalApi.register(
      "figureCheck", "lint", function () { return edaEsbuildExportName.lintJSON(); },
      {
        title: "图面规范检查",
        description: "检查当前原理图页并返回结构化问题清单（不弹窗、不标记）",
        returns: { type: "Promise<{ok,counts,findings,stats,rules}>", description: "问题清单与判定规则" },
      });
    eda.sys_ExternalApi.register(
      "figureCheck", "applyFix", function (args) {
        var a = args || {};
        return edaEsbuildExportName.applyFix(a.textId, a.x, a.y, a.opts || {});
      },
      {
        title: "按指定坐标移动文字",
        description: "严格按调用方给的坐标移动，不做搜索也不给建议；返回该位置是否仍碰撞",
        params: [
          { name: "textId", type: "string", description: "文字图元 ID（取自 lint 的 findings[].textId）", required: true },
          { name: "x", type: "number", description: "目标 X", required: true },
          { name: "y", type: "number", description: "目标 Y", required: true },
        ],
        returns: { type: "Promise<{ok,applied,collisionAfter}>", description: "执行结果与碰撞判定" },
      });
    eda.sys_ExternalApi.register(
      "figureCheck", "describe", function () { return edaEsbuildExportName.describePage(); },
      {
        title: "读取当前图页结构",
        description: "返回当前页的器件、网络、文字统计，供 agent 理解图纸",
        returns: { type: "Promise<{stats,parts,nets,missingBody}>", description: "图页结构摘要" },
      });
  }
} catch (e) { /* external API is optional */ }








































