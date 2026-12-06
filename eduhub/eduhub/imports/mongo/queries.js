// Requêtes MongoDB - lancer : docker exec eduhub-mongo mongosh --quiet /imports/queries.js
db = db.getSiblingDB("eduhub");
function t(s) { print("\n=== " + s + " ==="); }

t("1. USERS - Créer un utilisateur");
db.users.deleteOne({ user_id: "U9999" });
db.users.insertOne({ user_id: "U9999", first_name: "Test", last_name: "Etudiant",
  email: "test.etudiant@eduhub.tn", role: "student", country: "Tunisie",
  city: "Monastir", created_at: new Date() });

t("2. USERS - Consulter / rechercher par user_id");
printjson(db.users.findOne({ user_id: "U9999" }));

t("3. USERS - Modifier");
db.users.updateOne({ user_id: "U9999" }, { $set: { city: "Sousse" } });
printjson(db.users.findOne({ user_id: "U9999" }, { _id: 0, user_id: 1, city: 1 }));

t("3b. USERS - Supprimer");
printjson(db.users.deleteOne({ user_id: "U9999" }));

t("4. COURSES - Catalogue (5 premiers)");
printjson(db.courses.find({}, { _id: 0, course_id: 1, title: 1, level: 1 }).limit(5).toArray());

t("5. COURSES - Recherche textuelle 'Python'");
printjson(db.courses.find({ $text: { $search: "Python" } }, { _id: 0, course_id: 1, title: 1 }).toArray());

t("6. COURSES - Détail d'un cours");
printjson(db.courses.findOne({ course_id: "C001" }, { _id: 0 }));

t("7. COURSES - Associer des infos (ajouter un tag)");
db.courses.updateOne({ course_id: "C001" }, { $addToSet: { tags: "populaire" } });
printjson(db.courses.findOne({ course_id: "C001" }, { _id: 0, course_id: 1, tags: 1 }));

t("8. RATINGS - Enregistrer une notation");
db.ratings.deleteOne({ rating_id: "R99999" });
db.ratings.insertOne({ rating_id: "R99999", user_id: "U0100", course_id: "C001",
  score: 5, comment: "Super cours", created_at: new Date() });

t("9. RATINGS - Notes d'un utilisateur");
printjson(db.ratings.find({ user_id: "U0100" }, { _id: 0 }).limit(5).toArray());

t("10. RATINGS - Notes d'un cours");
printjson(db.ratings.find({ course_id: "C001" }, { _id: 0 }).limit(5).toArray());
db.ratings.deleteOne({ rating_id: "R99999" });

t("11. AGGREGATION - Top 5 cours par note moyenne (>= 10 avis)");
printjson(db.ratings.aggregate([
  { $group: { _id: "$course_id", avg: { $avg: "$score" }, n: { $sum: 1 } } },
  { $match: { n: { $gte: 10 } } },
  { $sort: { avg: -1 } }, { $limit: 5 },
  { $lookup: { from: "courses", localField: "_id", foreignField: "course_id", as: "c" } },
  { $project: { _id: 0, course_id: "$_id", title: { $first: "$c.title" },
                avg: { $round: ["$avg", 2] }, n: 1 } }
]).toArray());

t("12. AGGREGATION - Nombre de cours par catégorie");
printjson(db.courses.aggregate([{ $group: { _id: "$category", n: { $sum: 1 } } }, { $sort: { n: -1 } }]).toArray());

t("13. COHERENCE - Notes dont user_id/course_id n'existe pas (doit être 0)");
print("user inconnu   : " + db.ratings.aggregate([
  { $lookup: { from: "users", localField: "user_id", foreignField: "user_id", as: "u" } },
  { $match: { u: { $size: 0 } } }, { $count: "n" }]).toArray().length);
print("course inconnu : " + db.ratings.aggregate([
  { $lookup: { from: "courses", localField: "course_id", foreignField: "course_id", as: "c" } },
  { $match: { c: { $size: 0 } } }, { $count: "n" }]).toArray().length);
