// Storage layer - Communicates with Backend API
class Storage {
    // Tells the on-device food search index (index.html) to refresh, so a
    // food just logged or a custom food just edited shows up in search.
    notifyFoodsChanged() {
        try {
            window.dispatchEvent(new Event('lifestats:foods-changed'));
        } catch (e) { /* no listener yet is fine */ }
    }

    constructor() {
        this.userId = this.getUserId();
    }

    // Get or create user ID (Persist in LocalStorage still for identity)
    getUserId() {
        let userId = localStorage.getItem('lifestats_userId');
        if (!userId) {
            userId = 'user-' + Date.now() + '-' + Math.random().toString(36).substr(2, 9);
            localStorage.setItem('lifestats_userId', userId);
        }
        return userId;
    }

    // Save a meal (Async)
    async saveMeal(foodName, mealType, nutrition = null, servingInfo = null, timestamp = null, brandName = null) {
        const newMeal = {
            id: 'meal-' + Date.now(),
            userId: this.userId,
            foodName: foodName,
            brandName: brandName || null,
            mealType: mealType,
            nutrition: nutrition || { calories: 0, protein: 0, carbs: 0, fat: 0 },
            servingSize: servingInfo ? servingInfo.size : 1.0,
            servingUnit: servingInfo ? servingInfo.unit : 'serving',
            timestamp: timestamp || Date.now()
        };

        try {
            const response = await fetch('/api/meals', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(newMeal)
            });

            if (!response.ok) {
                throw new Error('Failed to save meal');
            }
            const saved = await response.json();
            this.notifyFoodsChanged();
            return saved;
        } catch (error) {
            console.error('Error saving meal:', error);
            // Fallback? Or just alert. For now, alert.
            alert('Error saving meal. Check connection.');
            return null;
        }
    }

    // Get meals (Async)
    async getMeals() {
        try {
            const response = await fetch(`/api/meals?userId=${encodeURIComponent(this.userId)}`);
            if (!response.ok) {
                throw new Error('Failed to fetch meals');
            }
            return await response.json();
        } catch (error) {
            console.error('Error fetching meals:', error);
            return [];
        }
    }

    // Get meals for today (Async) - Efficient filtering happens in JS for now, simpler
    async getTodaysMeals() {
        const meals = await this.getMeals();
        const today = new Date();
        today.setHours(0, 0, 0, 0);

        return meals.filter(meal => {
            const mealDate = new Date(meal.timestamp);
            mealDate.setHours(0, 0, 0, 0);
            return mealDate.getTime() === today.getTime();
        });
    }

    // Delete a meal (Async)
    async deleteMeal(mealId) {
        try {
            const response = await fetch(`/api/meals/${mealId}?userId=${encodeURIComponent(this.userId)}`, {
                method: 'DELETE'
            });
            if (!response.ok) {
                throw new Error('Failed to delete meal');
            }
            this.notifyFoodsChanged();
            return true;
        } catch (error) {
            console.error('Error deleting meal:', error);
            return false;
        }
    }
    // Update a meal (Async)
    async updateMeal(mealId, updates) {
        try {
            const response = await fetch(`/api/meals/${mealId}?userId=${encodeURIComponent(this.userId)}`, {
                method: 'PUT',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(updates)
            });
            if (!response.ok) {
                throw new Error('Failed to update meal');
            }
            this.notifyFoodsChanged();
            return true;
        } catch (error) {
            console.error('Error updating meal:', error);
            return false;
        }
    }

    // Save custom food (Async)
    async saveCustomFood(foodData) {
        try {
            // Inject user ID
            const payload = { ...foodData, userId: this.userId };

            const response = await fetch('/api/add-custom-food', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(payload)
            });

            if (!response.ok) {
                const err = await response.json();
                throw new Error(err.error || 'Failed to save custom food');
            }
            const saved = await response.json();
            this.notifyFoodsChanged();
            return saved;
        } catch (error) {
            console.error('Error saving custom food:', error);
            alert('Error saving custom food: ' + error.message);
            return null;
        }
    }

    // List custom foods/meals (Async)
    async listCustomFoods() {
        try {
            const response = await fetch(`/api/custom-foods?userId=${encodeURIComponent(this.userId)}`);
            if (!response.ok) {
                throw new Error('Failed to fetch custom foods');
            }
            return await response.json();
        } catch (error) {
            console.error('Error fetching custom foods:', error);
            return [];
        }
    }

    // Update custom food (Async)
    async updateCustomFood(foodId, foodData) {
        try {
            const payload = { ...foodData, userId: this.userId };
            const response = await fetch(`/api/custom-foods/${encodeURIComponent(foodId)}`, {
                method: 'PUT',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(payload)
            });

            if (!response.ok) {
                const err = await response.json();
                throw new Error(err.error || 'Failed to update custom food');
            }
            const updated = await response.json();
            this.notifyFoodsChanged();
            return updated;
        } catch (error) {
            console.error('Error updating custom food:', error);
            alert('Error updating custom food: ' + error.message);
            return null;
        }
    }

    // Delete custom food (Async)
    async deleteCustomFood(foodId) {
        try {
            const response = await fetch(`/api/custom-foods/${encodeURIComponent(foodId)}?userId=${encodeURIComponent(this.userId)}`, {
                method: 'DELETE'
            });
            if (!response.ok) {
                throw new Error('Failed to delete custom food');
            }
            this.notifyFoodsChanged();
            return true;
        } catch (error) {
            console.error('Error deleting custom food:', error);
            return false;
        }
    }
}

// Export for use in HTML
const storage = new Storage();
