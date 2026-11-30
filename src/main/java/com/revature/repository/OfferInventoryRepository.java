package com.revature.repository;

import java.util.List;
import java.util.Objects;

import com.revature.cardealer.Car;
import com.revature.cardealer.AccountRole;
import com.revature.cardealer.User;
import com.revature.service.UserAccountRepository;
import com.revature.cardealer.InventoryListing;
import com.revature.cardealer.Offer;
import com.revature.cardealer.PurchaseRequest;

public final class OfferInventoryRepository implements InventoryRepository {
    private final Offer inventory;
    private final UserAccountRepository accounts;

    public OfferInventoryRepository(Offer inventory) { this(inventory, null); }

    public OfferInventoryRepository(Offer inventory, UserAccountRepository accounts) {
        this.inventory = Objects.requireNonNull(inventory, "inventory");
        this.accounts = accounts;
    }

    @Override public int listingCount() { return inventory.getListingCount(); }
    @Override public List<InventoryListing> listings() { return inventory.getListings(); }
    @Override public List<PurchaseRequest> purchaseRequests() { return inventory.getPurchaseRequests(); }
    @Override public void addListing(String make, String model, int year, int price, int stockQuantity) {
        inventory.registerOffer(make, model, year, price, "yes", stockQuantity);
    }
    @Override public void removeListing(int listingId) { inventory.removeOffer(listingId); }
    @Override public void requestPurchase(String customerName, int listingId) {
        if (accounts == null) {
            inventory.setpOffer(customerName, listingId);
            return;
        }
        synchronized (accounts) {
            User owner = currentCustomer(customerName);
            inventory.setpOffer(customerName, listingId, owner.getAccountId());
        }
    }

    public void requestPurchase(User actor, int listingId) {
        if (accounts == null) { requestPurchase(actor.getUsername(), listingId); return; }
        synchronized (accounts) {
            User owner = currentCustomer(actor.getUsername());
            if (!Objects.equals(owner.getAccountId(), actor.getAccountId())
                    || !Objects.equals(owner.getSessionRevision(), actor.getSessionRevision())) {
                throw new SecurityException("customer identity or session retired");
            }
            inventory.setpOffer(owner.getUsername(), listingId, owner.getAccountId());
        }
    }

    private User currentCustomer(String username) {
        return accounts.findByUsername(username)
                .filter(u -> u.getRole() == AccountRole.CUSTOMER && u.getAccountId() != null)
                .orElseThrow(() -> new SecurityException("current customer identity required"));
    }
    @Override public int decideRequest(int requestId, int paymentMonths, boolean accepted) {
        if (accounts != null && accepted) throw new SecurityException("scoped approval requires the whole-purchase boundary");
        return inventory.setAccept(requestId, paymentMonths, accepted);
    }
    @Override public void rejectAllPendingRequests() { inventory.rejectAllOffers(); }
    @Override public Car carForListing(int listingId) { return inventory.getCarDB(listingId); }
}
