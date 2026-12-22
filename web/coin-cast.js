'use strict';
// Count the face explicitly chosen as 背. PDF8: 0背=6, 1背=7, 2背=8, 3背=9.
globalThis.CoinCast=Object.freeze({
  normalize(text){
    if(typeof text!=='string'||text.length>30)throw Error('每次请输入三枚硬币的结果，如“正正反”。');
    const result=text.replace(/[\s,，、;；]+/g,'');
    if(!/^[正反]{3}$/.test(result))throw Error('每次须有三个正或反，例如“正正反”；请核对朝上的三面。');
    return result;
  },
  valueOf(text,backFace='反'){
    if(!['正','反'].includes(backFace))throw Error('请先明确哪一面按原书的“背”计算。');
    return 6+[...this.normalize(text)].filter(face=>face===backFace).length;
  },
  // Preview only. Use the same lower-to-upper ordering as /api/meta.
  preview(lines,hexagrams){
    if(lines.length!==6||!lines.every(v=>[6,7,8,9].includes(v)))return null;
    const moving=lines.flatMap((v,i)=>v===6||v===9?[i+1]:[]);
    const lookup=bits=>hexagrams.find(h=>h.bits.every((bit,i)=>bit===bits[i]));
    const bits=lines.map(v=>v%2);
    const base=lookup(bits),changed=lookup(bits.map((bit,i)=>moving.includes(i+1)?1-bit:bit));
    return base&&changed?{base,changed,moving}:null;
  },
  sixValues(results,backFace='反'){
    if(!Array.isArray(results)||results.length!==6)throw Error('一卦需要六次投掷结果。');
    return results.map(result=>this.valueOf(result,backFace));
  }
});
