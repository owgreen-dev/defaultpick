import { nextMonday, schedule } from "./schedule";
import { sendWeeklyDigest } from "./weekly-digest";

schedule("weekly-digest", nextMonday, sendWeeklyDigest);
