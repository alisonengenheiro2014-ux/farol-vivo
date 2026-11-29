import { Capacitor, registerPlugin } from "./capacitor-core.js";

if (Capacitor.getPlatform() === "ios" && Capacitor.isPluginAvailable("FarolLivePhoto")) {
  window.farolLivePhoto = registerPlugin("FarolLivePhoto");
  window.dispatchEvent(new Event("farol:native-ready"));
}
