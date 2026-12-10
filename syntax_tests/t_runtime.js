var R = [];
function T(name, fn) {
  try { fn(); R.push(name + ": PASS"); }
  catch (e) { R.push(name + ": FAIL " + (e && e.message || e)); }
}
T("spread-array", function () { var a = [1, 2, 3]; var b = [...a, 4]; if (b.length !== 4) throw new Error("len"); });
T("spread-call", function () { function f(x, y) { return x + y; } var a = [1, 2]; if (f(...a) !== 3) throw new Error("sum"); });
T("destructuring-obj", function () { var p = { x: 1, y: 2 }; var q = p; var { x, y } = q; if (x !== 1 || y !== 2) throw new Error("val"); });
T("destructuring-arr", function () { var q = [1, 2]; var r = q; var [a, b] = r; if (a !== 1 || b !== 2) throw new Error("val"); });
T("template-literals", function () { var n = 5; var s = `n=${n}`; if (s !== "n=5") throw new Error("val"); });
T("default-params", function () { function f(a, b) { b = b || 9; return a + b; } if (f(1) !== 10) throw new Error("val"); });
T("computed-props", function () { var k = "kk"; var o = { [k]: 42 }; if (o.kk !== 42) throw new Error("val"); });
T("for-of", function () { var s = 0; var arr = [1, 2, 3]; for (var v of arr) s += v; if (s !== 6) throw new Error("val"); });
T("arrow-functions", function () { var f = (x) => x * 2; if (f(3) !== 6) throw new Error("val"); });
T("let-const", function () { let a = 1; const b = 2; if (a + b !== 3) throw new Error("val"); });
T("symbol", function () { if (typeof Symbol === "undefined") throw new Error("Symbol undefined"); var s = Symbol("x"); if (typeof s !== "symbol") throw new Error("type"); });
T("map-set", function () { if (typeof Map === "undefined" || typeof Set === "undefined") throw new Error("Map/Set undefined"); var m = new Map(); m.set("k", 1); if (m.get("k") !== 1) throw new Error("val"); });
T("new-promise", function () { var p = new Promise(function (res) { res(1); }); if (typeof p.then !== "function") throw new Error("no then"); });
T("array-from-2nd-param", function () { var a = Array.from({ length: 3 }, function (v, i) { return i; }); if (a[2] === undefined) throw new Error("2nd param ignored, got " + JSON.stringify(a)); });
T("console-log-error", function () { try { null.x; } catch (e) { console.log(e); } });
R.forEach(function (r) { console.log(r); });
