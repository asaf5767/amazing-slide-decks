USE_BATCH_KEY = False

class Table:
    def __init__(self):
        self.rows, self.loaded_batches = [], set()

def load(table, batch_id, rows):
    if USE_BATCH_KEY and batch_id in table.loaded_batches:
        return                      # same batch_id: skip the retry
    table.rows.extend(rows)
    table.loaded_batches.add(batch_id)
