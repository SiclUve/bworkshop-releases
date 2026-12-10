"use strict";
const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("mr", {
  getData: () => ipcRenderer.invoke("get-data"),
  getSettings: () => ipcRenderer.invoke("get-settings"),
  getState: () => ipcRenderer.invoke("get-state"),
  getHarvested: () => ipcRenderer.invoke("get-harvested"),
  getLang: () => ipcRenderer.invoke("get-lang"),
  setSettings: patch => ipcRenderer.send("set-settings", patch),
  toggleHarvest: (key, on) => ipcRenderer.send("toggle-harvest", key, on),
  resetHarvest: () => ipcRenderer.send("reset-harvest"),
  getKeys: () => ipcRenderer.invoke("get-keys"),
  setKey: (id, acc) => ipcRenderer.invoke("set-key", id, acc),
  recordingKeys: on => ipcRenderer.send("keys-recording", on),
  resetKeys: () => ipcRenderer.send("reset-keys"),
  win: what => ipcRenderer.send("win", what),
  platform: () => ipcRenderer.invoke("platform"),
  on: (channel, fn) => {
    if (["state", "settings", "harvested", "harvest-mode", "cursor", "mark-at", "keys"].includes(channel)) {
      ipcRenderer.on(channel, (_e, payload) => fn(payload));
    }
  },
});
