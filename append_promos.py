import json

# Load existing
with open('promo_vault_drafts.json', 'r') as f:
    existing = json.load(f)
existing_messages = set([e['message'].strip() for e in existing])

# Load new
with open('proposed_100_promos_v3.json', 'r') as f:
    new_promos = json.load(f)

# Filter just in case
final_promos = []
for p in new_promos:
    if p['message'].strip() not in existing_messages:
        final_promos.append(p)
        existing_messages.add(p['message'].strip()) # prevent duplicates within new

# Append
existing.extend(final_promos)

with open('promo_vault_drafts.json', 'w') as f:
    json.dump(existing, f, indent=4)

print(f"Appended {len(final_promos)} new unique promos. Vault now has {len(existing)} promos.")
