const fs = require('fs');
const path = require('path');

const codigo = fs.readFileSync(path.join(__dirname, '../../dist/userScript.js'), 'utf8');
fs.writeFileSync(path.join(__dirname, 'userScript.json'), JSON.stringify({ codigo }));
