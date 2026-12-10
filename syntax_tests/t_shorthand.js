var o = {
  sayHello: function () { console.log("explicit-method: PASS"); },
  greet() { console.log("method-shorthand: PASS"); }
};
o.sayHello();
o.greet();
