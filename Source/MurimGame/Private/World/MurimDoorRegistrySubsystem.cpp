#include "World/MurimDoorRegistrySubsystem.h"
#include "Components/BoxComponent.h"
#include "Core/MurimCollisionChannels.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "World/MurimDoorActor.h"

void UMurimDoorRegistrySubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	EnsureOpenStorefrontsLoaded();
}

void UMurimDoorRegistrySubsystem::EnsureOpenStorefrontsLoaded() const
{
	if (bOpenStorefrontsLoaded)
	{
		return;
	}
	bOpenStorefrontsLoaded = true;
	UMurimConfigFileLoader::LoadShuangjinOpenStorefrontBuildingIds(OpenStorefrontBuildingIds);
}

void UMurimDoorRegistrySubsystem::SetOpenStorefrontBuildingIdsForTest(const TSet<FString>& InBuildingIds)
{
	OpenStorefrontBuildingIds = InBuildingIds;
	bOpenStorefrontsLoaded = true;
}

bool UMurimDoorRegistrySubsystem::IsOpenStorefrontId(const FString& BuildingOrDoorId) const
{
	if (BuildingOrDoorId.IsEmpty())
	{
		return false;
	}
	EnsureOpenStorefrontsLoaded();
	if (OpenStorefrontBuildingIds.Contains(BuildingOrDoorId))
	{
		return true;
	}
	const int32 DoorIdx = BuildingOrDoorId.Find(TEXT("_Door_"));
	if (DoorIdx > 0)
	{
		return OpenStorefrontBuildingIds.Contains(BuildingOrDoorId.Left(DoorIdx));
	}
	return false;
}

bool UMurimDoorRegistrySubsystem::IsOpenStorefrontAperture(const AMurimDoorActor* Door) const
{
	if (!Door)
	{
		return false;
	}
	if (Door->ActorHasTag(TEXT("OpenStorefront")))
	{
		return true;
	}
	return IsOpenStorefrontId(Door->GetBuildingId()) || IsOpenStorefrontId(Door->GetDoorId());
}

void UMurimDoorRegistrySubsystem::RegisterDoor(AMurimDoorActor* Door)
{
	if (!Door)
	{
		return;
	}
	if (IsOpenStorefrontAperture(Door))
	{
		UE_LOG(LogMurimGame, Warning, TEXT("Rejected OpenStorefront non-door aperture '%s' (Building='%s')."),
		       *Door->GetDoorId(), *Door->GetBuildingId());
		if (UBoxComponent* HitBox = Door->GetInteractHitBox())
		{
			HitBox->SetCollisionResponseToChannel(ECC_MurimInteractable, ECR_Ignore);
			HitBox->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		}
		return;
	}
	for (const TWeakObjectPtr<AMurimDoorActor>& Existing : RegisteredDoors)
	{
		if (Existing.Get() == Door)
		{
			return;
		}
	}
	RegisteredDoors.Add(Door);
}

void UMurimDoorRegistrySubsystem::UnregisterDoor(AMurimDoorActor* Door)
{
	RegisteredDoors.RemoveAll(
	    [Door](const TWeakObjectPtr<AMurimDoorActor>& Ptr) { return !Ptr.IsValid() || Ptr.Get() == Door; });
}

void UMurimDoorRegistrySubsystem::StepAllDoors(float DeltaSeconds, bool bPaused, AMurimGhostCamera* ActiveCamera,
                                               double DoorNudgeMarginCm)
{
	bool bHasStale = false;
	for (const TWeakObjectPtr<AMurimDoorActor>& Ptr : RegisteredDoors)
	{
		if (AMurimDoorActor* Door = Ptr.Get())
		{
			Door->StepDoor(DeltaSeconds, bPaused, ActiveCamera, DoorNudgeMarginCm);
		}
		else
		{
			bHasStale = true;
		}
	}
	if (bHasStale)
	{
		RegisteredDoors.RemoveAll([](const TWeakObjectPtr<AMurimDoorActor>& Ptr) { return !Ptr.IsValid(); });
	}
}

void UMurimDoorRegistrySubsystem::ResetAllDoorsToClosed()
{
	RegisteredDoors.RemoveAll([](const TWeakObjectPtr<AMurimDoorActor>& Ptr) { return !Ptr.IsValid(); });
	for (const TWeakObjectPtr<AMurimDoorActor>& Ptr : RegisteredDoors)
	{
		if (AMurimDoorActor* Door = Ptr.Get())
		{
			Door->ResetDoorToClosed();
		}
	}
}

AMurimDoorActor* UMurimDoorRegistrySubsystem::FindDoorById(const FString& DoorId) const
{
	for (const TWeakObjectPtr<AMurimDoorActor>& Ptr : RegisteredDoors)
	{
		if (AMurimDoorActor* Door = Ptr.Get())
		{
			if (Door->GetDoorId() == DoorId)
			{
				return Door;
			}
		}
	}
	return nullptr;
}

TArray<AMurimDoorActor*> UMurimDoorRegistrySubsystem::GetRegisteredDoors() const
{
	TArray<AMurimDoorActor*> Out;
	Out.Reserve(RegisteredDoors.Num());
	for (const TWeakObjectPtr<AMurimDoorActor>& Ptr : RegisteredDoors)
	{
		if (AMurimDoorActor* Door = Ptr.Get())
		{
			Out.Add(Door);
		}
	}
	return Out;
}
