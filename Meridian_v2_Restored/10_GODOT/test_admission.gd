extends SceneTree

const Gate = preload("res://outdoor_admission.gd")
var passed := 0
var failed := 0


func check(ok: bool, description: String) -> void:
	if ok:
		passed += 1
	else:
		failed += 1
		printerr("FAIL ",description)


func _initialize() -> void:
	call_deferred("run")


func run() -> void:
	var registry := []
	for i in range(960):
		registry.append("resident_%03d"%i)
	var gate = Gate.new()
	check(gate.configure_census(registry),"full census")
	check(not gate.reserve_group("t",[],"S001"),"empty group")
	check(not gate.reserve_group("t",[13],"S001"),"non-string ID")
	check(not gate.reserve_group("t",[registry[0],registry[0]],"S001"),"duplicate member")
	check(not gate.reserve_group("",[registry[0]],"S001"),"empty ticket")
	check(not gate.reserve_group("t",[registry[0]],""),"empty street")
	for i in range(439):
		check(gate.reserve_group("r%d"%i,[registry[i]],"S001"),"take resident slot %d"%i)
		check(gate.commit_exit("r%d"%i),"commit resident %d"%i)
	check(not gate.reserve_group("family",[registry[439],registry[440]],"S001"),"family needs two free slots")
	check(gate.location(registry[439]).is_empty() and gate.counts().total==439,"failed family has zero impact")
	check(gate.arrive_indoors(registry[0],"r0"),"free one place")
	var family := [registry[439],registry[440]]
	check(gate.reserve_group("family",family,"S001"),"family enters reservation together")
	check(gate.counts().residents==440 and gate.counts().pending==2,"pending counts towards resident pool")
	check(gate.reserve_group("family",[registry[440],registry[439]],"S001"),"stable retry independent of order")
	check(not gate.reserve_group("other",family,"S001"),"cannot duplicate through another ticket")
	check(not gate.reserve_group("family",family,"S002"),"ticket tied to entry")
	check(not gate.move_to_street(family[0],"family","S002"),"pending actor cannot travel")
	check(not gate.arrive_indoors(family[0],"family"),"cannot partially cancel a family")
	check(not gate.reserve_group("overflow",[registry[441]],"S001"),"resident pool full")
	check(gate.commit_exit("family") and gate.commit_exit("family"),"idempotent commit")
	check(gate.counts().pending==0 and gate.counts().residents==440,"commit preserves global count")
	check(gate.move_to_street(family[0],"family","S009"),"street transition")
	check(gate.location(family[0]).street=="S009" and gate.counts().residents==440,"transfer is counted once")
	check(not gate.cancel_reservation("family"),"active family cannot be canceled")
	var special := ["player","visitor","animal","automaton","humanoid_anomaly","story_guest"]
	for i in range(54):
		special.append("visitor_%d"%i)
	for i in range(60):
		check(gate.reserve_group("s%d"%i,[special[i]],"S001"),"special slot %d"%i)
	check(gate.counts()=={"residents":440,"special":60,"total":500,"pending":60},"both caps and total")
	check(not gate.reserve_group("extra",["another visitor"],"S001"),"hard cap")
	check(not gate.configure_census([]),"cannot change active census")
	check(gate.arrive_indoors(family[1],"family"),"one family member returns")
	check(gate.counts().total==499 and gate.location(family[0]).state==Gate.OUTSIDE,"other family member remains")
	check(not gate.reserve_group("extra",["another visitor"],"S001"),"specials cannot borrow resident slot")
	var visual := Node3D.new()
	root.add_child(visual)
	visual.queue_free()
	await process_frame
	await process_frame
	check(gate.location(family[0]).street=="S009" and gate.counts().total==499,"visual unload retains logical owner")
	var saved: Dictionary = JSON.parse_string(JSON.stringify(gate.snapshot()))
	var replay = Gate.new()
	check(replay.configure_census(registry) and replay.restore_state(saved),"JSON save/load")
	check(replay.counts()==gate.counts() and replay.location(family[0])==gate.location(family[0]),"state after load")
	check(replay.cancel_reservation("s0") and replay.location("player").is_empty(),"cancel pending reservation")
	check(not replay.cancel_reservation("s0") and not replay.commit_exit("s0"),"late retry cannot release twice")
	check(replay.reserve_group("new-player",["player"],"S002") and replay.commit_exit("new-player"),"player re-enters")
	check(not replay.arrive_indoors("player","s0") and replay.location("player").ticket=="new-player","stale arrival")
	var before: Dictionary = replay.snapshot()
	var broken: Dictionary = before.duplicate(true)
	broken.tickets["s1"].members["unexpected"] = "S001"
	check(not replay.restore_state(broken) and replay.snapshot()==before,"atomic rejection of corrupt membership")
	broken = before.duplicate(true)
	broken.tickets["s1"].members[special[1]] = "S002"
	check(not replay.restore_state(broken) and replay.snapshot()==before,"reserved actor cannot teleport in save")
	broken = before.duplicate(true)
	broken.tickets["new-player"].members["player"] = ""
	check(not replay.restore_state(broken) and replay.snapshot()==before,"reject empty saved street")
	broken = before.duplicate(true)
	broken.tickets["again"] = broken.tickets["s1"].duplicate(true)
	check(not replay.restore_state(broken) and replay.snapshot()==before,"reject double owner")
	check(not replay.restore_state({"version":2}) and replay.snapshot()==before,"reject incompatible version")
	var other = Gate.new()
	other.configure_census([registry[0]])
	check(not other.restore_state(saved),"reject different census")
	check(not other.configure_census(["x","x"]),"duplicate census ID")
	var large := registry.duplicate()
	for i in range(41):
		large.append("extra%d"%i)
	check(not other.configure_census(large),"1000 census limit")
	check(gate.cancel_reservation("s0") and gate.cancel_reservation("s1"),"free two special slots")
	check(not gate.reserve_group("mixed",[registry[442],"guest1","guest2","guest3"],"S002"),"mixed family fails atomically")
	check(gate.location(registry[442]).is_empty() and gate.location("guest1").is_empty(),"mixed refusal no residue")
	check(gate.reserve_group("mixed",[registry[442],"guest1","guest2"],"S002"),"reserve mixed group")
	check(gate.cancel_reservation("mixed") and gate.counts().residents==439 and gate.counts().special==58,"cancel mixed group")
	print("ADMISSION passed=%d failed=%d"%[passed,failed])
	quit(0 if failed==0 else 1)
