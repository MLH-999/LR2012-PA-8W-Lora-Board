const out={};for(const q of ['1x4 2.54 贴片','1x5 2.54 贴片','1x3 2.54 贴片','NCD0603R1','NCD0603G1'])out[q]=await eda.lib_Device.search(q,undefined,undefined,undefined,8,1);return out;
