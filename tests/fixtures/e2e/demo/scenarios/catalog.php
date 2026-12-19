<?php
require 'app/bootstrap.php';
$objects = \Magento\Framework\App\Bootstrap::create(BP, $_SERVER)->getObjectManager();
$objects->get(\Magento\Framework\App\State::class)->setAreaCode('adminhtml');
$product = $objects->create(\Magento\Catalog\Model\Product::class);
$product->setSku('demo-70')->setName('Demo notebook')->setTypeId('simple')
    ->setAttributeSetId($product->getDefaultAttributeSetId())->setStatus(1)
    ->setVisibility(4)->setWebsiteIds([1])->setPrice(12)->setWeight(1)
    ->setStockData(['qty' => 15, 'is_in_stock' => 1]);
$objects->get(\Magento\Catalog\Api\ProductRepositoryInterface::class)->save($product);
