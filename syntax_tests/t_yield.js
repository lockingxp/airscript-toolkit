function* g() {
  yield 1;
}
var it = g();
console.log("yield: PASS");
