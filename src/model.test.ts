import { describe, expect, it } from "vitest";
import { activeLine, clock, exportable, reconcileRows, restoreTracks, rowsFromText, stem, withInstrumentals } from "./model";

describe("歌詞の登録と同期編集", () => {
  it("普通の歌詞に時刻を捏造しない", () => {
    const rows = rowsFromText("宇宙\r\n\r\n君へ");
    expect(rows.map(r => r.text)).toEqual(["宇宙","","君へ"]);
    expect(rows[1].instrumental).toBe(true);
    expect(rows.every(r => r.start === null && r.review)).toBe(true);
  });
  it("UTF-8 BOMとLRCメタデータを除き、表示用歌詞を保持する", () => {
    const rows = rowsFromText("\uFEFF[ti:曲]\n[00:12.50]宇宙\n[01:02:25]君へ");
    expect(rows.map(r => [r.text,r.start])).toEqual([["宇宙",12.5],["君へ",62.25]]);
  });
  it("同名音源と歌詞を全角・大小文字を正規化して対応させる", () => {
    expect(stem("ＳＯＮＧ.MP3")).toBe(stem("song.txt"));
  });
  it("未確定・逆順・範囲外の時刻は保存できない", () => {
    const rows = rowsFromText("A\nB");
    expect(exportable(rows)).toBe(false);
    rows[0].start = 10; rows[1].start = 9;
    expect(exportable(rows)).toBe(false);
    rows[1].start = 11;
    expect(exportable(rows, 10)).toBe(false);
    expect(exportable(rows, 12)).toBe(true);
    rows[1].start = Number.NaN;
    expect(exportable(rows)).toBe(false);
  });
  it("再生位置から対応する歌詞行を選ぶ", () => {
    const rows = rowsFromText("[00:02.00]A\n[00:05.00]B");
    expect(activeLine(rows,1)).toBe(-1);
    expect(activeLine(rows,2)).toBe(0);
    expect(activeLine(rows,5.1)).toBe(1);
  });
  it("歌詞の一部を削除しても残りの行の修正を保持する", () => {
    const rows = rowsFromText("間奏\n宇宙\n君へ");
    rows[1].start=12;rows[1].reading="ソラ";
    const updated = reconcileRows("宇宙\n君へ\n新しい行",rows);
    expect(updated[0].start).toBe(12);
    expect(updated[0].reading).toBe("ソラ");
    expect(updated[2].start).toBeNull();
  });
  it("不正な保存状態を破棄する", () => {
    expect(restoreTracks(null)).toEqual([]);
    expect(restoreTracks([{path:"a"}])).toEqual([]);
  });
  it("時刻表示の繰り上がり", () => {
    expect(clock(59.999)).toBe("01:00.00");
  });
});

it("伴奏の空行と元の行番号を保持し、編集後の行番号を更新する",()=>{
  const rows = rowsFromText("[ti:曲]\n  宇宙(そら)  \n\n君とFly away");
  expect(rows.map(row=>[row.text,row.source_line])).toEqual([["  宇宙(そら)  ",2],["",3],["君とFly away",4]]);
  rows[2].reading="キミトFly away"; rows[2].start=5;
  const updated=reconcileRows("君とFly away\n\n  宇宙(そら)  ",rows);
  expect(updated.map(row=>row.source_line)).toEqual([1,2,3]);
  expect(updated[0].reading).toBe("キミトFly away");
  const restored=restoreTracks([{id:"test",name:"曲.wav",path:"F:/曲.wav",lyrics:"君とFly away\n\n  宇宙(そら)  ",lines:updated}]);
  expect(restored[0].lines.map(row=>row.source_line)).toEqual([1,2,3]);
});

it("伴奏は前後の歌唱時刻から求め、歌唱修正を反映し未確定なら捏造しない", () => {
  const rows = rowsFromText("A\n\n\nB");
  rows[0].start=1; rows[0].end=3; rows[3].start=8; rows[3].end=9;
  const resolved=withInstrumentals(rows,10);
  expect(resolved.slice(1,3).map(r=>[r.start,r.end])).toEqual([[3,8],[3,8]]);
  expect(exportable(resolved,10)).toBe(true);
  rows[0].end=4;
  expect(withInstrumentals(rows,10)[1].start).toBe(4);
  rows[0].end=null;
  expect(withInstrumentals(rows,10)[1].start).toBeNull();
  expect(exportable(withInstrumentals(rows,10),10)).toBe(true);
});

it("旧保存データに欠けている伴奏行を原文から復元する", () => {
  const rows=rowsFromText("A\nB"); rows[0].start=1; rows[0].end=2; rows[1].start=5;
  const restored=restoreTracks([{id:"x",path:"x.wav",name:"x",lyrics:"A\n\nB",duration:8,lines:rows}]);
  expect(restored[0].lines.map(r=>[r.text,r.start])).toEqual([["A",1],["",2],["B",5]]);
});

it("手動の伴奏時刻は再描画・原文編集・復元で自動上書きしない", () => {
  const rows=rowsFromText("A\n\nB");
  rows[0].start=1; rows[0].end=3; rows[2].start=7;
  rows[1].start=3.5; rows[1].end=6.5;
  rows[1].instrumental_start_manual=true; rows[1].instrumental_end_manual=true;
  expect(withInstrumentals(rows,10)[1]).toMatchObject({start:3.5,end:6.5});
  const saved=restoreTracks([{id:"x",path:"x.wav",name:"x",lyrics:"A\n\nB",duration:10,lines:rows}]);
  expect(saved[0].lines[1]).toMatchObject({start:3.5,end:6.5,instrumental_start_manual:true});
});
