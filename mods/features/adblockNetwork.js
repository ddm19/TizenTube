if (typeof Response !== 'undefined' && Response.prototype.json) {
  Response.prototype.json = function () {
    return this.text().then((text) => JSON.parse(text));
  };
}

const typeDesc = Object.getOwnPropertyDescriptor(XMLHttpRequest.prototype, 'responseType');
const responseDesc = Object.getOwnPropertyDescriptor(XMLHttpRequest.prototype, 'response');

if (typeDesc && typeDesc.set && responseDesc && responseDesc.get) {
  Object.defineProperty(XMLHttpRequest.prototype, 'responseType', {
    configurable: true,
    enumerable: typeDesc.enumerable,
    get() {
      return this.__ttJson ? 'json' : typeDesc.get.call(this);
    },
    set(value) {
      this.__ttJson = value === 'json';
      this.__ttParsed = undefined;
      typeDesc.set.call(this, this.__ttJson ? 'text' : value);
    }
  });

  Object.defineProperty(XMLHttpRequest.prototype, 'response', {
    configurable: true,
    enumerable: responseDesc.enumerable,
    get() {
      const value = responseDesc.get.call(this);
      if (!this.__ttJson) return value;
      if (this.readyState !== 4) return null;
      if (this.__ttParsed === undefined) {
        try {
          this.__ttParsed = JSON.parse(value);
        } catch (e) {
          this.__ttParsed = null;
        }
      }
      return this.__ttParsed;
    }
  });
}
