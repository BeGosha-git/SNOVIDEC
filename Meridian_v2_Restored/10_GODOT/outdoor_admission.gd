extends RefCounted
## Runtime authority, accessed on the Godot main thread. One ticket per outing.

const RESIDENT_LIMIT := 440
const SPECIAL_LIMIT := 60
const TOTAL_LIMIT := 500
const CENSUS_LIMIT := 1000
const RESERVED := "reserved"
const OUTSIDE := "outside"

var _census := {}
var _tickets := {}
var _ticket_by_actor := {}
var _resident_count := 0


func configure_census(ids: Array) -> bool:
	if not _tickets.is_empty() or ids.size() > CENSUS_LIMIT:
		return false
	var checked := _unique_ids(ids)
	if checked.size() != ids.size():
		return false
	_census = checked
	return true


func _unique_ids(ids: Array) -> Dictionary:
	var result := {}
	for id in ids:
		if typeof(id) != TYPE_STRING or id.strip_edges().is_empty() or result.has(id):
			return {}
		result[id] = true
	return result


func reserve_group(ticket: String, ids: Array, street: String) -> bool:
	if ticket.strip_edges().is_empty() or street.strip_edges().is_empty() or ids.is_empty():
		return false
	var group := _unique_ids(ids)
	if group.size() != ids.size():
		return false
	var sorted_ids := group.keys()
	sorted_ids.sort()
	if _tickets.has(ticket):
		var current: Dictionary = _tickets[ticket]
		return current.request == sorted_ids and current.entry == street
	var residents := 0
	for id in ids:
		if _ticket_by_actor.has(id):
			return false
		if _census.has(id):
			residents += 1
	var total_after := _ticket_by_actor.size() + ids.size()
	var residents_after := _resident_count + residents
	if total_after > TOTAL_LIMIT or residents_after > RESIDENT_LIMIT or total_after - residents_after > SPECIAL_LIMIT:
		return false
	var members := {}
	for id in ids:
		members[id] = street
		_ticket_by_actor[id] = ticket
	_tickets[ticket] = {"entry": street, "request": sorted_ids, "members": members, "state": RESERVED}
	_resident_count = residents_after
	return true


func commit_exit(ticket: String) -> bool:
	if not _tickets.has(ticket):
		return false
	_tickets[ticket].state = OUTSIDE
	return true


func cancel_reservation(ticket: String) -> bool:
	if not _tickets.has(ticket) or _tickets[ticket].state != RESERVED:
		return false
	for id in _tickets[ticket].members:
		_forget_actor(id)
	_tickets.erase(ticket)
	return true


func move_to_street(id: String, ticket: String, street: String) -> bool:
	if not _is_outside(id, ticket) or street.strip_edges().is_empty():
		return false
	_tickets[ticket].members[id] = street
	return true


func arrive_indoors(id: String, ticket: String) -> bool:
	if not _is_outside(id, ticket):
		return false
	var members: Dictionary = _tickets[ticket].members
	members.erase(id)
	_forget_actor(id)
	if members.is_empty():
		_tickets.erase(ticket)
	return true


func _is_outside(id: String, ticket: String) -> bool:
	return _ticket_by_actor.has(id) and _ticket_by_actor[id] == ticket and _tickets[ticket].state == OUTSIDE


func _forget_actor(id: String) -> void:
	_ticket_by_actor.erase(id)
	if _census.has(id):
		_resident_count -= 1


func counts() -> Dictionary:
	var total := _ticket_by_actor.size()
	var pending := 0
	for group in _tickets.values():
		if group.state == RESERVED:
			pending += group.members.size()
	return {"residents": _resident_count, "special": total-_resident_count, "total":total, "pending":pending}


func location(id: String) -> Dictionary:
	if not _ticket_by_actor.has(id):
		return {}
	var ticket: String = _ticket_by_actor[id]
	var group: Dictionary = _tickets[ticket]
	return {"ticket":ticket, "street":group.members[id], "state":group.state}


func snapshot() -> Dictionary:
	var census := _census.keys()
	census.sort()
	return {"version":1, "census":census, "tickets":_tickets.duplicate(true)}


func restore_state(saved: Dictionary) -> bool:
	var census := _census.keys()
	census.sort()
	if saved.get("version") != 1 or saved.get("census") != census or typeof(saved.get("tickets")) != TYPE_DICTIONARY:
		return false
	# Validate into fresh dictionaries; a corrupt save leaves current state intact.
	var tickets := {}
	var owners := {}
	var residents := 0
	for ticket in saved.tickets:
		var group = saved.tickets[ticket]
		if typeof(ticket) != TYPE_STRING or ticket.strip_edges().is_empty() or typeof(group) != TYPE_DICTIONARY:
			return false
		if typeof(group.get("entry")) != TYPE_STRING or group.entry.strip_edges().is_empty():
			return false
		if group.get("state") not in [RESERVED, OUTSIDE] or typeof(group.get("request")) != TYPE_ARRAY:
			return false
		if typeof(group.get("members")) != TYPE_DICTIONARY or group.members.is_empty():
			return false
		var requests := _unique_ids(group.request)
		if requests.size() != group.request.size() or requests.is_empty() or requests.size() > TOTAL_LIMIT:
			return false
		if group.state == RESERVED and group.members.size() != requests.size():
			return false
		var requested_residents := 0
		for id in requests:
			if _census.has(id):
				requested_residents += 1
		if requested_residents > RESIDENT_LIMIT or requests.size()-requested_residents > SPECIAL_LIMIT:
			return false
		for id in group.members:
			var street = group.members[id]
			if not requests.has(id) or owners.has(id) or typeof(street) != TYPE_STRING or street.strip_edges().is_empty():
				return false
			if group.state == RESERVED and street != group.entry:
				return false
			owners[id] = ticket
			if _census.has(id):
				residents += 1
		var request_ids := requests.keys()
		request_ids.sort()
		tickets[ticket] = {"entry":group.entry, "request":request_ids, "state":group.state, "members":group.members.duplicate()}
	if owners.size() > TOTAL_LIMIT or residents > RESIDENT_LIMIT or owners.size()-residents > SPECIAL_LIMIT:
		return false
	_tickets = tickets
	_ticket_by_actor = owners
	_resident_count = residents
	return true
