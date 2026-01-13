from neo4j import GraphDatabase
import json
import os

class FilmGraph:
    def __init__(self, uri, username, password):
        """Neo4j bağlantısını başlat"""
        self.driver = None
        self.current_movie = None

        try:
            self.driver = GraphDatabase.driver(
                uri, auth=(username, password)
            )
            print("✔ Neo4j bağlantısı başarılı")
        except Exception as err:
            print(f"✖ Neo4j bağlantısı başarısız: {err}")

    def shutdown(self):
        """Veritabanı bağlantısını kapat"""
        if self.driver:
            self.driver.close()

    def search_movie(self, keyword):
        """Film adına göre arama yap"""
        if not keyword.strip():
            print("⚠ Lütfen bir film adı girin")
            return []

        cypher = """
        MATCH (m:Movie)
        WHERE toLower(m.title) CONTAINS toLower($key)
        RETURN m.title AS title, m.released AS year
        ORDER BY year DESC
        """

        movies = []
        try:
            with self.driver.session() as session:
                records = session.run(cypher, key=keyword)
                for r in records:
                    movies.append({
                        "title": r["title"],
                        "year": r["year"]
                    })
        except Exception as err:
            print(f"✖ Arama sırasında hata oluştu: {err}")

        return movies

    def show_movie_info(self, title):
        """Seçilen filmin detaylarını göster"""
        cypher = """
        MATCH (m:Movie {title:$title})
        OPTIONAL MATCH (m)<-[:DIRECTED]-(d:Person)
        OPTIONAL MATCH (m)<-[:ACTED_IN]-(a:Person)
        RETURN m.title AS title,
               m.released AS year,
               m.tagline AS tagline,
               collect(DISTINCT d.name) AS directors,
               collect(DISTINCT a.name) AS actors
        """

        try:
            with self.driver.session() as session:
                record = session.run(cypher, title=title).single()

                if not record:
                    print("✖ Film bulunamadı")
                    return None

                print("\n" + "-" * 50)
                print(f"🎬 {record['title']}")
                print(f"📅 Vizyon Yılı: {record['year']}")

                if record["tagline"]:
                    print(f"💬 Slogan: {record['tagline']}")

                print("\n🎥 Yönetmenler:")
                if record["directors"] and record["directors"][0]:
                    for d in record["directors"]:
                        print(f" - {d}")
                else:
                    print(" Yönetmen bilgisi bulunamadı")

                print("\n🎭 Oyuncular:")
                actors = [a for a in record["actors"] if a]
                for i, actor in enumerate(actors[:5], 1):
                    print(f" {i}. {actor}")

                if len(actors) > 5:
                    print(f" ... ve {len(actors) - 5} kişi daha")

                print("-" * 50)

                return record

        except Exception as err:
            print(f"✖ Detaylar getirilirken hata oluştu: {err}")
            return None

    def export_graph(self, title):
        """Seçilen film için graph.json oluştur"""
        cypher = """
        MATCH (m:Movie {title:$title})
        OPTIONAL MATCH (m)<-[:DIRECTED]-(d:Person)
        OPTIONAL MATCH (m)<-[:ACTED_IN]-(a:Person)
        RETURN m,
               collect(DISTINCT d) AS directors,
               collect(DISTINCT a) AS actors
        """

        try:
            with self.driver.session() as session:
                record = session.run(cypher, title=title).single()

                if not record:
                    print("✖ Film bulunamadı")
                    return False

                nodes = []
                edges = []

                movie = record["m"]
                nodes.append({
                    "id": movie["title"],
                    "type": "Movie",
                    "properties": dict(movie)
                })

                def add_person(person, relation):
                    if not person:
                        return

                    pid = person["name"]

                    if not any(n["id"] == pid for n in nodes):
                        nodes.append({
                            "id": pid,
                            "type": "Person",
                            "properties": dict(person)
                        })

                    edges.append({
                        "source": pid,
                        "target": movie["title"],
                        "relation": relation
                    })

                for d in record["directors"]:
                    add_person(d, "DIRECTED")

                for a in record["actors"]:
                    add_person(a, "ACTED_IN")

                graph = {
                    "nodes": nodes,
                    "links": edges
                }

                os.makedirs("exports", exist_ok=True)
                with open("exports/graph.json", "w", encoding="utf-8") as f:
                    json.dump(graph, f, indent=2, ensure_ascii=False)

                print("✔ graph.json başarıyla oluşturuldu")
                print(f" Düğümler: {len(nodes)} | Bağlantılar: {len(edges)}")
                return True

        except Exception as err:
            print(f"✖ JSON oluşturulurken hata oluştu: {err}")
            return False


def show_menu():
    print("""
==============================
 MovieGraph CLI
==============================
1) Film Ara
2) Film Detaylarını Göster
3) graph.json Oluştur
4) Çıkış
==============================
""")


def main():
    URI = "neo4j://127.0.0.1:7687"
    USER = "neo4j"
    PASSWORD = "12345678"

    app = FilmGraph(URI, USER, PASSWORD)
    if not app.driver:
        return

    results = []
    selected = None

    while True:
        show_menu()
        choice = input("Seçiminiz (1-4): ").strip()

        if choice == "1":
            key = input("Film adı: ")
            results = app.search_movie(key)


            if results:
                for i, m in enumerate(results, 1):
                    print(f"{i}) {m['title']} ({m['year'] or 'Bilinmiyor'})")
            else:
                print("Sonuç bulunamadı")

        elif choice == "2":
            if not results:
                print("⚠ Önce film araması yapmalısınız")
                continue

            try:
                idx = int(input("Film numarası: "))
                selected = results[idx - 1]
                app.show_movie_info(selected["title"])
            except:
                print("⚠ Geçersiz giriş")

        elif choice == "3":
            if not selected:
                print("⚠ Film seçilmedi")
                continue
            app.export_graph(selected["title"])

        elif choice == "4":
            app.shutdown()
            print("Program sonlandırıldı")
            break

        else:
            print("⚠ Geçersiz seçenek")


if __name__ == "__main__":
    main()
