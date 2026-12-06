const found = {};
for (const key of ['C2913202', 'C365743', 'C962342', 'C141836', 'C80670', 'C132554', 'C481302']) {
  const items = await eda.lib_Device.search(key, undefined, undefined, undefined, 5, 1);
  found[key] = items;
}
return found;
