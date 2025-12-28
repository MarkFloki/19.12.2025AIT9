import pymongo
import sys

CONNECTION_STRING = "mongodb+srv://my_admin:W1AzJYXB75Lg2NkQ@floki.ogfyium.mongodb.net/?appName=Floki"


class T9Context:
    def __init__(self, connection_string):
        print("Подключение к базе...")
        try:
            self.client = pymongo.MongoClient(connection_string)
            self.db = self.client["t9_db"]
            self.bigrams = self.db["links"]
            self.trigrams = self.db["trigrams"]
            self.global_stats = self.db["global_stats"]
            self.client.admin.command('ping')
            print("База подключена.")
        except Exception as e:
            print(f"Ошибка: {e}")
            sys.exit(1)

    def learn(self, text):
        words = text.strip().split()
        if len(words) < 1: return

        print(f"Обучение: '{text}'")

        for word in words:
            self.global_stats.update_one(
                {"word": word.lower()},
                {"$inc": {"count": 1}},
                upsert=True
            )

        if len(words) >= 2:
            for i in range(len(words) - 1):
                w1 = words[i].lower()
                w2 = words[i + 1].lower()
                self.bigrams.update_one(
                    {"word": w1},
                    {"$inc": {f"next.{w2}": 1}},
                    upsert=True
                )


        if len(words) >= 3:
            for i in range(len(words) - 2):
                w1 = words[i].lower()
                w2 = words[i + 1].lower()
                w3 = words[i + 2].lower()

                phrase = f"{w1} {w2}"

                self.trigrams.update_one(
                    {"phrase": phrase},
                    {"$inc": {f"next.{w3}": 1}},
                    upsert=True
                )
        print("Данные и контекст сохранены.")

    def get_candidates(self, collection, key, key_field="word"):
        doc = collection.find_one({key_field: key})
        candidates = []
        if doc and "next" in doc:
            sorted_items = sorted(doc["next"].items(), key=lambda item: item[1], reverse=True)
            candidates = sorted_items
        return candidates

    def predict_smart(self, input_text):
        parts = input_text.strip().split()
        if not parts: return []

        suggestions = []
        seen_words = set()

        if len(parts) >= 2:
            last_two = f"{parts[-2].lower()} {parts[-1].lower()}"
            tri_candidates = self.get_candidates(self.trigrams, last_two, "phrase")

            for word, count in tri_candidates[:3]:
                if word not in seen_words:
                    suggestions.append(f"{word} (отлично подходит к '{last_two}')")
                    seen_words.add(word)

        if len(suggestions) < 3:
            last_one = parts[-1].lower()
            bi_candidates = self.get_candidates(self.bigrams, last_one, "word")

            for word, count in bi_candidates:
                if len(suggestions) >= 3: break
                if word not in seen_words:
                    suggestions.append(f"{word} (обычно идет после '{last_one}')")
                    seen_words.add(word)

        if len(suggestions) < 3:
            top_globals = self.global_stats.find().sort("count", -1).limit(5)
            for item in top_globals:
                if len(suggestions) >= 3: break
                word = item["word"]
                if word not in seen_words:
                    suggestions.append(f"{word} (просто популярное)")
                    seen_words.add(word)

        return suggestions


if __name__ == "__main__":
    app = T9Context(CONNECTION_STRING)

    while True:
        print("\n" + "-" * 30)
        print("1. Обучить")
        print("2. Предсказать")
        print("3. Выход")

        choice = input("Выбор: ")

        if choice == "1":
            phrase = input("Фраза: ")
            app.learn(phrase)

        elif choice == "2":
            text = input("Текст: ")
            results = app.predict_smart(text)

            if not results:
                print("Нет вариантов.")
            else:
                print(f"\nВарианты:")
                for res in results:
                    print(f"   - {res}")

        elif choice == "3":
            break